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

    def test_enhancement(self):
        for mode in ("Original","Clean document","Black and white","Grayscale"):
            self.assertEqual(core.enhance(self.doc,mode).size,self.doc.size)

if __name__=="__main__":
    unittest.main()
