"""Conservative document geometry correction and non-destructive review.

Geometry detection happens on a reduced-resolution copy. Cropping is offered
only when a contrasted paper outline is visible on all four sides. Deskew
expands the canvas instead of clipping corners. Neither operation invents
document content.
"""
from dataclasses import dataclass
import math

import cv2
import numpy as np
from PIL import Image

from . import core


@dataclass(frozen=True)
class ReviewOptions:
    mode: str = "Smart document"
    intensity: int = 85
    crop: bool = False
    deskew: bool = False


@dataclass(frozen=True)
class ReviewResult:
    image: Image.Image
    notes: tuple
    cropped: bool
    angle: float


def _small(image, limit=1200):
    gray = np.asarray(image.convert("L"))
    h, w = gray.shape
    scale = min(1., limit / max(h, w))
    return cv2.resize(gray, (max(1,round(w*scale)), max(1,round(h*scale))),
                      interpolation=cv2.INTER_AREA), scale


def detect_paper_bounds(image):
    """Return a padded (left, top, right, bottom) or None if uncertain.

    Only bright paper against darker surroundings, fully inside the capture,
    is eligible. A rectangular crop retains any content near a tilted edge.
    White-on-white scanner beds deliberately fail closed.
    """
    gray, scale = _small(image)
    h, w = gray.shape
    if min(h,w) < 100:
        return None
    _, bright = cv2.threshold(cv2.GaussianBlur(gray,(5,5),0),
                             0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    edges = cv2.morphologyEx(bright,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
    contours, _ = cv2.findContours(edges,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours,key=cv2.contourArea,reverse=True)[:4]:
        area = cv2.contourArea(contour)
        if not .48*w*h <= area <= .96*w*h:
            continue
        perimeter = cv2.arcLength(contour,True)
        poly = cv2.approxPolyDP(contour,.018*perimeter,True)
        if len(poly) != 4 or not cv2.isContourConvex(poly):
            continue
        x,y,bw,bh = cv2.boundingRect(poly)
        edge = max(3,round(min(w,h)*.009))
        if min(x,y,w-(x+bw),h-(y+bh)) < edge:
            continue
        if bw < w*.64 or bh < h*.64 or area/(bw*bh) < .76:
            continue
        # Verify that the outside along each side really is darker than paper.
        # Erosion/dilation rings follow the polygon, not an internal form line.
        outline = np.zeros_like(gray)
        cv2.fillConvexPoly(outline,poly.reshape(4,2),255)
        k = max(3,round(min(w,h)*.012)) | 1
        kernel = np.ones((k,k),np.uint8)
        inside = (outline>0)&(cv2.erode(outline,kernel)==0)
        outside = (outline==0)&(cv2.dilate(outline,kernel)>0)
        if not inside.any() or not outside.any():
            continue
        if float(np.median(gray[inside])) - float(np.median(gray[outside])) < 22:
            continue
        # Do not remove much page margin even with a confident edge.
        pad = max(3,round(min(w,h)*.012))
        sx, sy = image.width/w, image.height/h
        box=(max(0,math.floor((x-pad)*sx)),max(0,math.floor((y-pad)*sy)),
             min(image.width,math.ceil((x+bw+pad)*sx)),
             min(image.height,math.ceil((y+bh+pad)*sy)))
        if box == (0,0,image.width,image.height):
            return None
        return box
    return None


def estimate_skew(image):
    """Estimate a small page rotation (degrees), or None if evidence is weak.

    Multiple horizontal or vertical content lines must agree. Limit the
    angle to 7 degrees to avoid mistaking portrait/landscape for skew.
    """
    gray, _ = _small(image)
    h,w=gray.shape
    if min(h,w)<90:
        return None
    bg=cv2.morphologyEx(gray,cv2.MORPH_CLOSE,np.ones((19,19),np.uint8))
    ink=cv2.subtract(bg,gray)
    # Ignore outer page edges, platen borders and stitching canvas boundaries.
    margin=max(4,round(min(w,h)*.045))
    ink[:margin]=0; ink[-margin:]=0; ink[:,:margin]=0; ink[:,-margin:]=0
    edge=cv2.Canny(ink,35,100)
    lines=cv2.HoughLinesP(edge,1,np.pi/720,threshold=max(25,round(w*.075)),
                         minLineLength=max(25,round(min(w,h)*.14)),
                         maxLineGap=max(6,round(min(w,h)*.015)))
    if lines is None:
        return None
    candidates=[]
    for x1,y1,x2,y2 in lines.reshape(-1,4):
        length=math.hypot(x2-x1,y2-y1)
        raw=math.degrees(math.atan2(y2-y1,x2-x1))
        angle=(raw+45)%90-45
        if abs(angle)<=7:
            horizontal=abs(x2-x1)>=abs(y2-y1)
            band = (y1+y2)/2/h if horizontal else (x1+x2)/2/w
            candidates.append((angle,length,horizontal,band))
    if len(candidates)<3:
        return None
    angles=np.array([c[0] for c in candidates])
    weights=np.array([c[1] for c in candidates])
    # Find the strongest consensus, rather than averaging unrelated lines.
    best=max(angles,key=lambda a:float(weights[np.abs(angles-a)<=.75].sum()))
    mask=np.abs(angles-best)<=.75
    members=[c for c,agree in zip(candidates,mask) if agree]
    if len(members)<3 or weights[mask].sum()<.70*weights.sum():
        return None
    bands={(c[2],int(c[3]*12)) for c in members}
    if len(bands)<3 or weights[mask].sum()<.60*min(w,h):
        return None
    return float(np.average(angles[mask],weights=weights[mask]))


def review(image, options=ReviewOptions()):
    if not isinstance(options.intensity,int) or not 0<=options.intensity<=100:
        raise ValueError("Enhancement intensity must be 0–100.")
    im=image.convert("RGB")
    notes=[]; cropped=False; angle=0.
    if options.crop:
        box=detect_paper_bounds(im)
        if box:
            im=im.crop(box)
            cropped=True
            notes.append("Paper edges cropped; review every margin.")
        else:
            notes.append("Crop skipped: four clear paper edges not found.")
    if options.deskew:
        estimated=estimate_skew(im)
        if estimated is None:
            notes.append("Deskew skipped: not enough agreeing lines.")
        elif abs(estimated)<.25:
            notes.append("Page already appears straight.")
        else:
            angle=estimated
            # Positive PIL rotation corrects positive down-right image slope.
            im=im.rotate(angle,resample=Image.Resampling.BICUBIC,
                         expand=True,fillcolor="white")
            notes.append(f"Straightened {angle:+.1f}° without clipping corners.")
    if options.intensity and options.mode!="Original":
        im=core.enhance(im,options.mode,options.intensity)
    return ReviewResult(im,tuple(notes),cropped,angle)
