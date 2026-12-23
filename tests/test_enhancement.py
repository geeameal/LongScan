import unittest

import numpy as np
from PIL import Image, ImageDraw

from longscan import core, enhancement as e


def ruled_page():
    im=Image.new("RGB",(580,860),(235,235,235))
    d=ImageDraw.Draw(im)
    for y in range(45,820,82):
        d.line((40,y,540,y),fill="black",width=3)
    d.line((40,30,40,825),fill="black",width=3)
    d.line((540,30,540,825),fill="black",width=3)
    return im


class EnhancementTests(unittest.TestCase):
    def test_crop_visible_paper_preserves_margin(self):
        original=Image.new("RGB",(680,960),(35,35,35))
        original.paste(ruled_page(),(50,50))
        box=e.detect_paper_bounds(original)
        self.assertIsNotNone(box)
        self.assertLessEqual(box[0],50)
        self.assertLessEqual(box[1],50)
        self.assertGreaterEqual(box[2],630)
        self.assertGreaterEqual(box[3],910)
        result=e.review(original,e.ReviewOptions("Original",100,True,False))
        self.assertTrue(result.cropped)
        self.assertLess(result.image.width,original.width)
        self.assertGreaterEqual(result.image.width,580)

    def test_ambiguous_edges_never_crop(self):
        # Cropped scanner exposure or white platen: no external outline.
        blank=Image.new("RGB",(600,900),"white")
        for im in (blank,ruled_page()):
            result=e.review(im,e.ReviewOptions("Original",100,True,False))
            self.assertFalse(result.cropped)
            self.assertEqual(result.image.tobytes(),im.tobytes())
        truncated=Image.new("RGB",(680,960),(35,35,35))
        truncated.paste(ruled_page(),(0,50))
        self.assertIsNone(e.detect_paper_bounds(truncated))

    def test_deskew_both_directions_and_keep_entire_canvas(self):
        for angle in (-3.5,3.5):
            rotated=ruled_page().rotate(angle,expand=True,fillcolor="white",
                                        resample=Image.Resampling.BICUBIC)
            result=e.review(rotated,e.ReviewOptions("Original",100,False,True))
            self.assertAlmostEqual(result.angle,-angle,delta=.45)
            self.assertGreaterEqual(result.image.width,rotated.width)
            self.assertGreaterEqual(result.image.height,rotated.height)
            self.assertAlmostEqual(e.estimate_skew(result.image),0,delta=.3)

    def test_no_deskew_on_blank(self):
        original=Image.new("RGB",(500,800),"white")
        result=e.review(original,e.ReviewOptions("Original",100,False,True))
        self.assertEqual(result.angle,0)
        self.assertEqual(result.image.tobytes(),original.tobytes())

    def test_intensity_endpoint_and_blend(self):
        im=ruled_page()
        self.assertEqual(core.enhance(im,"Smart document",0).tobytes(),im.tobytes())
        full=core.enhance(im,"Smart document",100)
        half=core.enhance(im,"Smart document",50)
        self.assertEqual(half.tobytes(),Image.blend(im,full,.5).tobytes())
        self.assertEqual(core.enhance(im,"Original",100).tobytes(),im.tobytes())
        for bad in (-1,101,1.5):
            with self.assertRaises(ValueError):e.review(im,e.ReviewOptions(intensity=bad))

    def test_smart_shadow_and_color_preservation(self):
        w,h=720,900
        # Strong but gradual neutral shadows plus a mild scanner color cast.
        vals=np.tile(np.linspace(135,238,w,dtype=np.float32),(h,1))
        rgb=np.stack([vals-4,vals,vals+4],axis=2).astype(np.uint8)
        raw=Image.fromarray(rgb)
        d=ImageDraw.Draw(raw)
        d.line((65,210,655,210),width=4,fill=(50,50,50))
        d.line((60,460,400,460),width=4,fill=(25,60,148))
        d.rectangle((490,600,665,800),fill=(155,55,40))
        d.ellipse((530,640,630,760),fill=(186,147,109))
        original=np.asarray(raw).copy()
        result=np.asarray(core.enhance(raw,"Smart document",100))
        self.assertGreater(result[80,50].mean(),235)
        self.assertLess(result[210,300].mean(),100)
        self.assertGreater(int(result[460,200,2])-int(result[460,200,0]),85)
        self.assertLess(np.abs(result[700,580].astype(int)-original[700,580].astype(int)).mean(),18)
        self.assertTrue(np.array_equal(np.asarray(raw),original))

if __name__=="__main__":
    unittest.main()
