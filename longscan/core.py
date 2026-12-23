"""Image alignment and multipage export; no scanner hardware required."""
from dataclasses import dataclass
from pathlib import Path
import io
import os
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageOps, ImageEnhance
from pypdf import PdfReader, PdfWriter
import pypdfium2 as pdfium
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

PAPER = {
    "Long bond (8.5 x 13 in)": (8.5, 13),
    "Legal (8.5 x 14 in)": (8.5, 14),
    "Letter (8.5 x 11 in)": (8.5, 11),
    "A4 (210 x 297 mm)": (210 / 25.4, 297 / 25.4),
}

@dataclass(frozen=True)
class Alignment:
    dx: int
    dy: int
    confidence: float
    reliable: bool
    message: str

def load_image(path):
    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")

def prepare_pair(top, bottom):
    """Normalize a very small width mismatch without changing aspect ratio."""
    a, b = top.convert("RGB"), bottom.convert("RGB")
    if abs(a.width - b.width) > a.width * .05:
        raise ValueError("Scans have very different widths. Use the same scan resolution and area for both halves.")
    if a.width != b.width:
        b = b.resize((a.width, round(b.height * a.width / b.width)), Image.Resampling.LANCZOS)
    return a, b

def expected_offset(top, bottom, paper):
    return max(1, min(top.height - 1, round(top.width * paper[1] / paper[0] - bottom.height)))

def _ink(image, scale):
    gray = np.array(image.convert("L"))
    resized = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    # A blurred local background estimate makes matching tolerant of lighting differences.
    bg = cv2.GaussianBlur(resized, (0, 0), 5)
    return np.maximum(bg.astype(np.float32) - resized.astype(np.float32), 0)

def estimate_alignment(top, bottom, paper):
    """Find a conservative 2-D translation in a bounded overlap search.

    Coordinates are the position of the lower image relative to the upper image.
    Multiple content-rich templates vote; ambiguous results require manual review.
    """
    a, b = prepare_pair(top, bottom)
    expected = expected_offset(a, b, paper)
    scale = min(1., 950 / a.width)
    aa, bb = _ink(a, scale), _ink(b, scale)
    ah, aw = aa.shape
    bh, bw = bb.shape
    pred = expected * scale
    # Search around plausible geometry, allowing significant repositioning error.
    margin = max(25, int(ah * .18))
    ymin, ymax = max(1, int(pred) - margin), min(int(ah * .80), int(pred) + margin)
    x_margin = max(5, round(aw * .055))
    votes = []
    # Use distinct horizontal bands near the top of the second scan.
    for frac in (.035, .12, .22, .33, .43):
        y = int(bh * frac)
        ph = min(max(28, int(bh * .15)), bh - y, ah - y - ymin)
        x = int(bw * .17)
        pw = int(bw * .66)
        if ph < 24 or pw < 25:
            continue
        patch = bb[y:y+ph, x:x+pw]
        if patch.std() < 2.0:
            continue
        sx = max(0, x-x_margin); ex = min(aw, x+x_margin+pw)
        sy = max(0, y+ymin); ey = min(ah, y+ymax+ph)
        region = aa[sy:ey, sx:ex]
        if region.shape[0] < ph or region.shape[1] < pw:
            continue
        res = cv2.matchTemplate(region, patch, cv2.TM_CCOEFF_NORMED)
        _, peak, _, (mx, my) = cv2.minMaxLoc(res)
        if not np.isfinite(peak):
            continue
        dx, dy = sx+mx-x, sy+my-y
        # Compare the best peak to alternatives outside a small tolerance window.
        masked = res.copy()
        radius = 7
        masked[max(0,my-radius):my+radius+1, max(0,mx-radius):mx+radius+1] = -1
        alternative = float(masked.max()) if masked.size else -1
        votes.append((dx, dy, float(peak), float(peak)-alternative))
    if not votes:
        return Alignment(0, expected, 0, False, "No distinctive overlapping text found. Adjust manually before adding.")
    # Cluster independent votes by translation, favor high scores and agreement.
    def cluster(v):
        return [u for u in votes if abs(u[0]-v[0]) <= 4 and abs(u[1]-v[1]) <= 5]
    best = max(votes, key=lambda v: sum(max(0,u[2]-.25) for u in cluster(v)))
    group = cluster(best)
    dx = round(float(np.median([v[0] for v in group])) / scale)
    dy = round(float(np.median([v[1] for v in group])) / scale)
    score = float(np.mean([v[2] for v in group]))
    distinctive = float(np.mean([v[3] for v in group]))
    reliable = (len(group)>=2 and score>=.55 and distinctive>=.035) or (len(group)==1 and score>=.88 and distinctive>=.12)
    reliable = reliable and 0 < dy < a.height and abs(dx) < a.width*.06
    if not reliable:
        return Alignment(dx, max(1,min(dy,a.height-1)), score, False,
                         "Overlap match is uncertain. Check seams and adjust the pixel offsets manually.")
    return Alignment(dx, dy, score, True, "Overlap found. Inspect the preview before adding the page.")

def stitch(top, bottom, dx, dy):
    """Compose the scans with a seam in a low-ink part of the overlap.

    No generative filling; all actual content comes from the supplied images.
    """
    a, b = prepare_pair(top, bottom)
    dx, dy = int(dx), int(dy)
    if not 0 < dy < a.height:
        raise ValueError("Vertical offset must leave an overlap between scans (1 to %d pixels)." % (a.height-1))
    if abs(dx) >= a.width*.20:
        raise ValueError("Horizontal offset is too large. Reposition the paper or adjust alignment.")
    xmin, xmax = min(0,dx), max(a.width,dx+b.width)
    ymax = max(a.height,dy+b.height)
    if ymax > a.height+b.height:
        raise ValueError("Invalid alignment.")
    result = Image.new("RGB", (xmax-xmin, ymax), "white")
    result.paste(a, (-xmin,0))
    # Pick a seam in the middle half of the overlap; keep complete rows on one side.
    overlap = min(a.height-dy,b.height)
    xlo, xhi = max(0,dx), min(a.width,dx+b.width)
    g1 = np.asarray(a.convert("L"))[dy:dy+overlap,xlo:xhi]
    g2 = np.asarray(b.convert("L"))[:overlap,xlo-dx:xhi-dx]
    start, end = int(overlap*.25), max(int(overlap*.75),int(overlap*.25)+1)
    ink = np.mean((g1<180)|(g2<180),axis=1)
    # Stable tie-break towards center, avoiding text as far as possible.
    idx = np.arange(start,end)
    seam = int(idx[np.argmin(ink[start:end] + .02*np.abs(idx-overlap*.5)/max(1,overlap))])
    if seam < b.height:
        result.paste(b.crop((0,seam,b.width,b.height)),(dx-xmin,dy+seam))
    return result

def _document_color(image, smart=False):
    """Flatten uneven paper illumination and improve legibility.

    The correction is estimated at reduced resolution and applied to the
    original-resolution pixels. Dense photographic regions and colored ink
    are protected with soft masks; no text or pixels are synthesized.
    """
    rgb = np.asarray(image.convert("RGB"))
    h, w = rgb.shape[:2]
    factor = min(1., 1050 / max(h, w))
    sw, sh = max(1, round(w*factor)), max(1, round(h*factor))
    small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    # Estimate local paper brightness from surrounding light areas, not text.
    # Closing restores light values under letters and form lines.
    k = max(9, round(min(sw, sh)*.045))
    k += 1-k%2
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT,(k,k))
    background = cv2.morphologyEx(gray,cv2.MORPH_CLOSE,kernel)
    background = cv2.GaussianBlur(background,(0,0),max(2.,k*.28))
    # Detect dense colored/dark areas (e.g. ID photo or tinted table header).
    # A small stamp/text stroke won't occupy enough of the local window.
    sat = small.max(2).astype(np.int16)-small.min(2).astype(np.int16)
    darkness = background.astype(np.int16)-gray.astype(np.int16)
    occupancy = ((sat > 26) | (darkness > 33) | (gray < 95)).astype(np.float32)
    density = cv2.blur(occupancy,(k,k))
    protected = np.clip((density-.28)/.44,0,1)
    protected = cv2.GaussianBlur(protected,(0,0),max(1.,k*.15))
    protection = cv2.resize(np.uint8(protected*255),(w,h),interpolation=cv2.INTER_LINEAR)
    bg = cv2.resize(background,(w,h),interpolation=cv2.INTER_LINEAR)

    # Process row strips to keep memory use predictable at high scan DPI.
    output = np.empty_like(rgb)
    for start in range(0,h,256):
        end=min(h,start+256)
        pix=rgb[start:end].astype(np.float32)
        luminance=cv2.cvtColor(pix,cv2.COLOR_RGB2GRAY)
        local_bg=bg[start:end].astype(np.float32)
        # Lift only by a bounded amount so very dark content is not mistaken
        # for paper. A tone curve deepens dark strokes without thresholding.
        gain=np.clip(249./np.maximum(local_bg,115. if smart else 175.),1.,2.12 if smart else 1.39)
        normalized=np.clip((luminance*gain-8.)/(246.-8.),0.,1.)
        target=255.*np.power(normalized,1.35 if smart else 1.42)
        # Gently whiten neutral near-paper pixels; no binary background mask.
        saturation=pix.max(axis=2)-pix.min(axis=2)
        near_paper=np.clip((luminance-local_bg+25.)/25.,0.,1.)
        neutral=1.-np.clip((saturation-10.)/30.,0.,1.)
        target=target+(255.-target)*near_paper*neutral*.9
        # Luminance adjustment preserves colored ink hue. When lightening,
        # blend towards white; when darkening, scale channels uniformly.
        brighter=np.clip((target-luminance)/np.maximum(255.-luminance,1.),0.,1.)
        darken=np.clip(target/np.maximum(luminance,1.),0.,1.)
        adjusted=pix*darken[:,:,None]+(255.-pix)*brighter[:,:,None]
        # Keep substantial colored regions close to original colors/tones.
        sat_guard=np.clip((saturation-22. if smart else saturation-30.)/60.,0.,1.)*(.86 if smart else .55)
        photo_guard=protection[start:end].astype(np.float32)/255.*(.98 if smart else .94)
        guard=np.maximum(sat_guard,photo_guard)[:,:,None]
        corrected=adjusted*(1.-guard)+pix*guard
        output[start:end]=np.clip(corrected+.5,0,255).astype(np.uint8)
    return Image.fromarray(output)


def enhance(image, mode, intensity=100):
    """Apply a reversible filter blend; geometry is handled separately."""
    im = image.convert("RGB")
    if not isinstance(intensity,int) or not 0<=intensity<=100:
        raise ValueError("Enhancement intensity must be 0–100.")
    if mode == "Original" or intensity == 0:
        return im
    if mode == "Grayscale":
        out=im.convert("L").convert("RGB")
    elif mode == "Gentle contrast":
        out=ImageOps.autocontrast(im, cutoff=.35)
    elif mode == "Clean document":
        out=_document_color(im)
    elif mode == "Smart document":
        out=_document_color(im,smart=True)
    elif mode == "Black and white":
        gray = np.array(im.convert("L"))
        out = Image.fromarray(cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY,35,15)).convert("RGB")
    else:
        raise ValueError("Unknown enhancement.")
    return out if intensity==100 else Image.blend(im,out,intensity/100.)

@dataclass(frozen=True, eq=False)
class ImportedPDFPage:
    """Reference to an immutable source PDF snapshot and a zero-based page."""
    data: bytes
    index: int
    source_name: str
    paper: tuple

    def preview(self, dpi=200, max_side=3200):
        """Render for review only; original PDF page objects are used at export."""
        doc = pdfium.PdfDocument(self.data)
        try:
            page = doc[self.index]
            try:
                w, h = page.get_size()
                scale = min(dpi / 72, max_side / max(w, h))
                bitmap = page.render(scale=scale, fill_color=(255,255,255,255))
                try:
                    return bitmap.to_pil().convert("RGB").copy()
                finally:
                    bitmap.close()
            finally:
                page.close()
        finally:
            doc.close()


def import_pdf(path):
    """Read a PDF once and append references to its pages without re-encoding."""
    path = Path(path)
    data = path.read_bytes()
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported. Import an unlocked copy.")
    n = len(reader.pages)
    if not n:
        raise ValueError("This PDF has no pages.")
    doc = pdfium.PdfDocument(data)
    try:
        if len(doc) != n:
            raise ValueError("PDF page count could not be verified.")
        pages = []
        for i in range(n):
            page = doc[i]
            try:
                w, h = page.get_size()
                if w <= 0 or h <= 0:
                    raise ValueError(f"Invalid dimensions on PDF page {i+1}.")
                paper = (w / 72, h / 72)
                pages.append((ImportedPDFPage(data, i, path.name, paper), paper))
            finally:
                page.close()
        return pages
    finally:
        doc.close()


def load_capture(path, dpi=300):
    """Load one captured half; render a one-page PDF at the selected scan DPI."""
    if Path(path).suffix.lower() != ".pdf":
        return load_image(path)
    pages = import_pdf(path)
    if len(pages) != 1:
        raise ValueError("Top/Bottom capture requires a single-page PDF. Use Import PDF to append a multipage file.")
    return pages[0][0].preview(dpi=dpi,max_side=9000)


# (JPEG quality, maximum effective DPI). High keeps the captured resolution.
EXPORT_PRESETS = {
    "High quality (original resolution)": (92, None),
    "Balanced (up to 200 DPI)": (82, 200),
    "Small file (up to 150 DPI)": (65, 150),
}


def _scan_pdf(image, paper, quality, max_dpi=None):
    """Build one newly scanned page without cropping, respecting paper size."""
    stream = io.BytesIO()
    w, h = paper[0]*72, paper[1]*72
    pdf = canvas.Canvas(stream, pagesize=(w,h), pageCompression=1)
    im = image.convert("RGB")
    s = min(w/im.width,h/im.height)
    if max_dpi is not None:
        ratio = min(1., max_dpi*s/72)
        if ratio<1:
            im=im.resize((max(1,round(im.width*ratio)),max(1,round(im.height*ratio))),
                         Image.Resampling.LANCZOS)
            s=min(w/im.width,h/im.height)
    buf = io.BytesIO()
    try:
        im.save(buf,format="JPEG",quality=quality,subsampling=0,optimize=True)
    except OSError:
        # Some Pillow/libjpeg builds cannot optimize very large or noisy
        # images into a memory buffer. Preserve the preset and retry safely.
        buf=io.BytesIO()
        im.save(buf,format="JPEG",quality=quality,subsampling=0,optimize=False)
    buf.seek(0)
    pdf.drawImage(ImageReader(buf),(w-im.width*s)/2,(h-im.height*s)/2,im.width*s,im.height*s)
    pdf.showPage()
    pdf.save()
    stream.seek(0)
    return stream


def export_pdf(pages, path, quality=92, *, preset=None):
    """Export queued scans and original PDF pages in their selected order.

    Imported page objects are copied, not rendered or recompressed. This is a
    new PDF, not an incremental update of the original signed document.
    """
    if not pages:
        raise ValueError("Add at least one reviewed page first.")
    max_dpi=None
    if preset is not None:
        if preset not in EXPORT_PRESETS:
            raise ValueError("Unknown PDF export quality preset.")
        quality,max_dpi=EXPORT_PRESETS[preset]
    dest = Path(path)
    if dest.suffix.lower() != ".pdf":
        dest = dest.with_suffix(".pdf")
    writer = PdfWriter()
    writer.add_metadata({"/Title": "LongScan document"})
    sources = {}
    for image, paper in pages:
        if isinstance(image, ImportedPDFPage):
            key = id(image.data)
            if key not in sources:
                sources[key] = PdfReader(io.BytesIO(image.data))
            writer.add_page(sources[key].pages[image.index])
        else:
            reader = PdfReader(_scan_pdf(image, paper, quality, max_dpi))
            writer.add_page(reader.pages[0])
    # Write atomically so a failed export cannot truncate an existing PDF.
    fd, tmp = tempfile.mkstemp(prefix=".longscan-", suffix=".pdf", dir=dest.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            writer.write(out)
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return dest
