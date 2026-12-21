"""Scanner providers: Windows WIA and experimental local eSCL/AirScan."""
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
import ipaddress
import io
import sys
import tempfile
import threading
import time
import urllib.request
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET

from PIL import Image, ImageOps

@dataclass(frozen=True)
class Scanner:
    name: str
    provider: str
    identifier: str

    def __str__(self):
        return f"{self.name}  [{self.provider}]"

@contextmanager
def _com():
    if sys.platform != "win32":
        raise RuntimeError("WIA requires Windows. Image import still works.")
    import pythoncom
    pythoncom.CoInitialize()
    try:
        from win32com.client import Dispatch
        yield Dispatch
    finally:
        pythoncom.CoUninitialize()

def _members(collection):
    for i in range(1,collection.Count+1):
        yield collection.Item(i)

def _prop(properties, ident):
    for p in _members(properties):
        if p.PropertyID == ident:
            return p
    return None

def _named(properties, name):
    for p in _members(properties):
        if str(p.Name).casefold() == name.casefold():
            return str(p.Value)
    return ""

def _set_prop(properties, ident, value, required=False):
    try:
        p = _prop(properties, ident)
        if p is None or p.IsReadOnly:
            if required:
                raise ValueError(f"Scanner property {ident} is unavailable.")
            return False
        p.Value = int(value)
        return True
    except Exception:
        if required:
            raise
        return False

def discover_wia():
    devices=[]
    if sys.platform!="win32":
        return devices
    with _com() as Dispatch:
        mgr = Dispatch("WIA.DeviceManager")
        for dev in _members(mgr.DeviceInfos):
            if int(dev.Type) == 1:
                name = _named(dev.Properties,"Name") or _named(dev.Properties,"Description") or "Windows scanner"
                devices.append(Scanner(name,"WIA",str(dev.DeviceID)))
    return devices

def scan_wia(scanner, dpi):
    with _com() as Dispatch:
        mgr = Dispatch("WIA.DeviceManager")
        info = next((x for x in _members(mgr.DeviceInfos) if str(x.DeviceID)==scanner.identifier),None)
        if info is None:
            raise RuntimeError("Scanner is no longer available. Refresh the scanner list.")
        device = info.Connect()
        _set_prop(device.Properties,3088,2) # WIA_DPS_DOCUMENT_HANDLING_SELECT: flatbed.
        items = list(_members(device.Items))
        if not items:
            raise RuntimeError("Driver supplied no scanning items.")
        item = next((it for it in items if "flatbed" in _named(it.Properties,"Item Name").lower()),items[0])
        props = item.Properties
        _set_prop(props,6146,1)  # WIA intent: color
        for key in (6147,6148):
            _set_prop(props,key,dpi)
        for key in (6149,6150):
            _set_prop(props,key,0)
        # Set maximum available full-bed extent, bounded to A4-class dimensions.
        # Driver limits depend on the resulting resolution; query after setting DPI.
        for ext, res, inches in ((6151,6147,8.5),(6152,6148,297/25.4)):
            try:
                r=_prop(props,res); p=_prop(props,ext)
                if r is not None and p is not None and not p.IsReadOnly:
                    actual=int(r.Value)
                    desired=round(actual*inches)
                    try: desired=min(desired,int(p.SubTypeMax))
                    except Exception: pass
                    if desired>0: _set_prop(props,ext,desired)
            except Exception: pass
        # BMP is a WIA baseline format; some drivers may prefer JPEG.
        formats=[("{B96B3CAB-0728-11D3-9D7B-0000F81EF32E}",".bmp"),
                 ("{B96B3CAE-0728-11D3-9D7B-0000F81EF32E}",".jpg")]
        # Do not retry a physical scan automatically when a driver fails.
        supported=[]
        try: supported=[str(x).upper() for x in _members(item.Formats)]
        except Exception: pass
        fmt,suffix=next(((f,s) for f,s in formats if f in supported),formats[0])
        image=item.Transfer(fmt)
        with tempfile.TemporaryDirectory(prefix="longscan-") as td:
            dest=Path(td)/("scan"+suffix)
            image.SaveFile(str(dest))
            with Image.open(dest) as im:
                return im.convert("RGB")

# Local-network eSCL (AirScan). Standard HTTP on the LAN only.
SCAN_NS="http://schemas.hp.com/imaging/escl/2011/05/03"
PWG_NS="http://www.pwg.org/schemas/2010/12/sm"
ET.register_namespace("scan",SCAN_NS)
ET.register_namespace("pwg",PWG_NS)

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

_OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}),_NoRedirect())

def _local_host(host):
    try:
        ip=ipaddress.ip_address(host)
        return ip.version==4 and any(ip in ipaddress.ip_network(net) for net in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","169.254.0.0/16","127.0.0.0/8"))
    except ValueError:
        return False

def _validated_base(value):
    value=value.strip()
    if not value.startswith(("http://","https://")):
        value="http://"+value
    p=urllib.parse.urlsplit(value)
    if p.scheme not in ("http","https") or not _local_host(p.hostname or "") or p.username or p.password or p.query or p.fragment:
        raise ValueError("Enter a local IPv4 scanner address (for example 192.168.1.25).")
    # Keep an explicitly supplied resource path; otherwise default to /eSCL.
    path=p.path.rstrip("/") or "/eSCL"
    return urllib.parse.urlunsplit((p.scheme,p.netloc,path,"",""))

def _request(url, method="GET", data=None, timeout=8, max_bytes=4*1024*1024):
    headers={"Accept":"*/*"}
    if data is not None:
        headers["Content-Type"]="application/xml"
    req=urllib.request.Request(url,data=data,headers=headers,method=method)
    with _OPENER.open(req,timeout=timeout) as response:
        body=response.read(max_bytes+1)
        if len(body)>max_bytes: raise ValueError("Scanner response exceeds the size limit.")
        return response.status,response.headers,body

def _tag(element):
    return element.tag.rsplit("}",1)[-1]

def _first(root, name, default=None):
    return next((e.text for e in root.iter() if _tag(e)==name and e.text),default)

def _capabilities(base):
    _,_,body=_request(base+"/ScannerCapabilities")
    root=ET.fromstring(body)
    if _tag(root)!="ScannerCapabilities": raise ValueError("No valid eSCL scanner capabilities returned.")
    platen=next((e for e in root.iter() if _tag(e)=="Platen"),None)
    if platen is None: raise ValueError("This device does not advertise an eSCL flatbed.")
    return root,platen

def check_escl(address):
    base=_validated_base(address)
    root,_=_capabilities(base)
    name=_first(root,"MakeAndModel") or _first(root,"ModelName") or f"Network scanner at {urllib.parse.urlsplit(base).hostname}"
    return Scanner(name,"eSCL (beta)",base)

def discover_escl(seconds=3):
    from zeroconf import Zeroconf, ServiceBrowser, IPVersion
    zc=Zeroconf(ip_version=IPVersion.V4Only)
    discovered={}
    lock=threading.Lock()
    class Listener:
        def add_service(self,zc,service_type,name):
            info=zc.get_service_info(service_type,name,timeout=1200)
            if not info: return
            # Only IPv4 on the user's local network.
            for address in info.parsed_addresses():
                if not _local_host(address): continue
                props=info.properties
                path=(props.get(b"rs") or b"eSCL").decode(errors="replace").lstrip("/")
                scheme="https" if service_type.startswith("_uscans.") else "http"
                base=f"{scheme}://{address}:{info.port}/{path}"
                label=(props.get(b"ty") or name.encode()).decode(errors="replace").split("._")[0]
                with lock: discovered[base]=Scanner(label,"eSCL (beta)",base)
        def update_service(self,zc,service_type,name):
            self.add_service(zc,service_type,name)
        def remove_service(self,zc,service_type,name):
            pass
    listener=Listener()
    browsers=[]
    try:
        for service_type in ("_uscan._tcp.local.","_uscans._tcp.local."):
            browsers.append(ServiceBrowser(zc,service_type,listener))
        time.sleep(seconds)
        with lock: return list(discovered.values())
    finally:
        for browser in browsers: browser.cancel()
        zc.close()

def scan_escl(scanner,dpi):
    base=_validated_base(scanner.identifier)
    _,platen=_capabilities(base)
    maxw=int(_first(platen,"MaxWidth","2550"))
    maxh=int(_first(platen,"MaxHeight","3508"))
    w=min(2550,maxw); h=min(3508,maxh)
    modes=[e.text for e in platen.iter() if _tag(e)=="ColorMode"]
    mode="RGB24" if not modes or "RGB24" in modes else ("Grayscale8" if "Grayscale8" in modes else modes[0])
    resolutions=[]
    for el in platen.iter():
        if _tag(el)=="DiscreteResolution":
            try: resolutions.append((int(_first(el,"XResolution")),int(_first(el,"YResolution"))))
            except (TypeError,ValueError): pass
    x,y=min(resolutions,key=lambda p:abs(p[0]-dpi)+abs(p[1]-dpi)) if resolutions else (dpi,dpi)
    formats=[e.text for e in platen.iter() if _tag(e) in ("DocumentFormat","DocumentFormatExt") and e.text]
    fmt="image/jpeg" if not formats or "image/jpeg" in formats else ("image/png" if "image/png" in formats else None)
    if fmt is None: raise RuntimeError("This scanner does not advertise JPEG or PNG output. Use its Windows driver or import images.")
    def add(parent,ns,tag,value=None):
        el=ET.SubElement(parent,f"{{{ns}}}{tag}")
        if value is not None: el.text=str(value)
        return el
    root=ET.Element(f"{{{SCAN_NS}}}ScanSettings")
    add(root,PWG_NS,"Version","2.0")
    regions=add(root,PWG_NS,"ScanRegions"); reg=add(regions,PWG_NS,"ScanRegion")
    for k,v in (("Height",h),("Width",w),("ContentRegionUnits","escl:ThreeHundredthsOfInches"),("XOffset",0),("YOffset",0)):
        add(reg,PWG_NS,k,v)
    add(root,PWG_NS,"InputSource","Platen")
    add(root,SCAN_NS,"ColorMode",mode)
    add(root,SCAN_NS,"XResolution",x); add(root,SCAN_NS,"YResolution",y)
    add(root,PWG_NS,"DocumentFormat",fmt)
    payload=ET.tostring(root,encoding="utf-8",xml_declaration=True)
    status,headers,_=_request(base+"/ScanJobs","POST",payload,timeout=30)
    loc=headers.get("Location")
    if status!=201 or not loc: raise RuntimeError("Scanner did not create a scan job.")
    supplied=urllib.parse.urlsplit(urllib.parse.urljoin(base+"/ScanJobs/",loc))
    source=urllib.parse.urlsplit(base)
    # Scanner controls the job path, not the destination host.
    if not supplied.path.startswith(source.path.rstrip("/")+"/ScanJobs/"):
        raise RuntimeError("Scanner returned an unexpected job path.")
    job=urllib.parse.urlunsplit((source.scheme,source.netloc,supplied.path,"",""))
    try:
        deadline=time.monotonic()+95
        while True:
            try:
                _,_,data=_request(job.rstrip("/")+"/NextDocument",timeout=45,max_bytes=100*1024*1024)
                with Image.open(io.BytesIO(data)) as im: return im.convert("RGB")
            except urllib.error.HTTPError as e:
                if e.code not in (404,409,503) or time.monotonic()>deadline: raise
                time.sleep(.8)
    finally:
        try: _request(job,"DELETE",timeout=4)
        except Exception: pass

def scan(scanner,dpi):
    if scanner.provider=="WIA": return scan_wia(scanner,dpi)
    if scanner.provider=="eSCL (beta)": return scan_escl(scanner,dpi)
    raise RuntimeError("Unknown scanner provider.")
