import io
import unittest
from unittest.mock import patch
from PIL import Image
from longscan import scanners

CAP=b"""<scan:ScannerCapabilities xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03"><scan:MakeAndModel>Demo Flatbed</scan:MakeAndModel><scan:Platen><scan:MaxWidth>2550</scan:MaxWidth><scan:MaxHeight>3508</scan:MaxHeight><scan:ColorMode>RGB24</scan:ColorMode><scan:DocumentFormat>image/jpeg</scan:DocumentFormat></scan:Platen></scan:ScannerCapabilities>"""

class ScannerTests(unittest.TestCase):
    def test_private_ip_only(self):
        self.assertEqual(scanners._validated_base("192.168.1.50"),"http://192.168.1.50/eSCL")
        for url in ("https://example.com","http://8.8.8.8","http://user:pass@192.168.1.50"):
            with self.assertRaises(ValueError):scanners._validated_base(url)
    def test_mock_network_scan(self):
        jpg=io.BytesIO();Image.new("RGB",(100,150),"white").save(jpg,"JPEG")
        seen=[]
        def mock(url,method="GET",data=None,**kw):
            seen.append((url,method,data))
            if url.endswith("/ScannerCapabilities"): return 200,{},CAP
            if url.endswith("/ScanJobs"):
                self.assertEqual(method,"POST")
                self.assertIn(b"Platen",data); self.assertIn(b"300",data)
                return 201,{"Location":"/eSCL/ScanJobs/demo"},b""
            if url.endswith("/NextDocument"): return 200,{},jpg.getvalue()
            if method=="DELETE":return 200,{},b""
            raise AssertionError(url)
        with patch("longscan.scanners._request",side_effect=mock):
            dev=scanners.check_escl("192.168.1.50")
            self.assertEqual(dev.name,"Demo Flatbed")
            self.assertEqual(scanners.scan_escl(dev,300).size,(100,150))
            self.assertEqual(seen[-1][1],"DELETE")
if __name__=="__main__":
    unittest.main()
