import random
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader
from longscan import core

def sample(width=1000,height=1530):
    rng=random.Random(73)
    image=Image.new("RGB",(width,height),"white")
    draw=ImageDraw.Draw(image)
    draw.rectangle((40,30,width-40,height-30),outline="black",width=2)
    for y in range(70,height-70,29):
        draw.line((40,y,width-40,y),fill=(180,180,180),width=1)
        for x in (63,298,520,755):
            draw.text((x,y+7),f"DEMO {rng.randrange(100000,999999)}",fill="black")
            if rng.random()>.5:
                draw.rectangle((x+100,y+9,x+rng.randrange(108,151),y+15),fill="black")
    return image

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.doc=sample()
        self.paper=(8.5,13)

    def test_detect_and_stitch_long_bond(self):
        a=self.doc.crop((0,0,1000,1375))
        b=self.doc.crop((0,155,1000,1530))
        result=core.estimate_alignment(a,b,self.paper)
        self.assertTrue(result.reliable,result)
        self.assertLessEqual(abs(result.dx),2,result)
        self.assertLessEqual(abs(result.dy-155),2,result)
        stitched=core.stitch(a,b,0,155)
        self.assertEqual(stitched.size,self.doc.size)
        # Exact alignment should reproduce all rows, with no duplication.
        self.assertEqual(stitched.tobytes(),self.doc.tobytes())

    def test_horizontal_shift(self):
        padded=Image.new("RGB",(1020,1530),"white")
        padded.paste(self.doc,(0,0))
        a=padded.crop((0,0,1000,1375));b=padded.crop((9,155,1009,1530))
        result=core.estimate_alignment(a,b,self.paper)
        self.assertTrue(result.reliable,result)
        self.assertLessEqual(abs(result.dx-9),3,result)
        self.assertLessEqual(abs(result.dy-155),3,result)
        stitched=core.stitch(a,b,9,155)
        self.assertEqual(stitched.size,(1009,1530))

    def test_blank_overlap_is_not_reliable(self):
        a=Image.new("RGB",(1000,1375),"white")
        result=core.estimate_alignment(a,a,self.paper)
        self.assertFalse(result.reliable)

    def test_manual_bounds(self):
        a=self.doc.crop((0,0,1000,1375))
        for offsets in ((0,0),(0,1375),(500,200)):
            with self.assertRaises(ValueError):core.stitch(a,a,*offsets)

    def test_mixed_paper_sizes_pdf(self):
        with tempfile.TemporaryDirectory() as td:
            dest=core.export_pdf([(self.doc,self.paper),(self.doc,(8.5,14))],Path(td)/"demo.pdf")
            pdf=PdfReader(dest)
            self.assertEqual(len(pdf.pages),2)
            self.assertEqual(float(pdf.pages[0].mediabox.width),612)
            self.assertEqual(float(pdf.pages[0].mediabox.height),936)
            self.assertEqual(float(pdf.pages[1].mediabox.height),1008)

    def test_clean_document_lifts_uneven_paper_and_preserves_ink(self):
        import numpy as np
        w,h=900,1200
        # Artificial uneven gray/blue cast and one scan seam; no personal data.
        vals=np.tile(np.linspace(190,238,w,dtype=np.float32),(h,1))
        vals[h//2:]-=10
        rgb=np.stack([vals-4,vals,vals+4],axis=2).astype(np.uint8)
        raw=Image.fromarray(rgb)
        d=ImageDraw.Draw(raw)
        d.line((70,300,830,300),fill=(68,68,68),width=4)
        d.line((90,660,700,660),fill=(30,58,145),width=3)
        d.rectangle((670,750,850,1020),fill=(156,55,46))
        d.ellipse((710,790,810,930),fill=(186,147,109))
        clean=core.enhance(raw,"Clean document")
        a=np.asarray(clean)
        before=np.asarray(raw)
        self.assertGreater(a[100,100].mean(),245)
        self.assertGreater(a[1130,100].mean(),235)
        self.assertLess(a[300,400].mean(),before[300,400].mean())
        blue=a[660,300].astype(int)
        self.assertGreater(blue[2]-blue[0],75)
        # Large colored photo region stays close to original values.
        self.assertLess(np.abs(a[860,760].astype(int)-before[860,760]).mean(),15)
        self.assertEqual(clean.size,raw.size)
        self.assertEqual(core.enhance(raw,"Original").tobytes(),raw.tobytes())

    def test_enhancement(self):
        for mode in ("Original","Clean document","Gentle contrast","Black and white","Grayscale"):
            self.assertEqual(core.enhance(self.doc,mode).size,self.doc.size)

if __name__=="__main__":
    unittest.main()
