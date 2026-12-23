"""PDF quality controls preserve page geometry and original imported content."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from pypdf import PdfReader
from longscan import core


class ExportQualityTests(unittest.TestCase):
    def test_presets_reduce_capture_resolution_and_file_size(self):
        # Deterministic noisy texture stresses PDF JPEG compression.
        rng=np.random.default_rng(17)
        image=Image.fromarray(rng.integers(0,256,(2600,1700,3),dtype=np.uint8))
        paper=(8.5,13)
        with tempfile.TemporaryDirectory() as td:
            sizes=[];pixels=[]
            for i,preset in enumerate(core.EXPORT_PRESETS):
                path=core.export_pdf([(image,paper)],Path(td)/f"preset{i}.pdf",preset=preset)
                page=PdfReader(path).pages[0]
                sizes.append(path.stat().st_size)
                pixels.append(page.images[0].image.size)
                self.assertEqual(float(page.mediabox.width),612)
                self.assertEqual(float(page.mediabox.height),936)
            self.assertEqual(pixels[0],(1700,2600))
            self.assertEqual(pixels[1],(1700,2600))
            self.assertEqual(pixels[2],(1275,1950))
            self.assertGreater(sizes[0],sizes[1])
            self.assertGreater(sizes[1],sizes[2])

    def test_small_preset_never_upscales_or_recompresses_imported_pdf(self):
        image=Image.new("RGB",(170,260),"white")
        with tempfile.TemporaryDirectory() as td:
            original=core.export_pdf([(image,(8.5,13))],Path(td)/"original.pdf")
            raw=PdfReader(original).pages[0].images[0].data
            result=core.export_pdf(core.import_pdf(original)+[(image,(8.5,13))],
                                   Path(td)/"mixed.pdf",preset=list(core.EXPORT_PRESETS)[-1])
            pages=PdfReader(result).pages
            self.assertEqual(pages[0].images[0].data,raw)
            self.assertEqual(pages[1].images[0].image.size,image.size)

    def test_invalid_preset_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,"Unknown PDF export"):
                core.export_pdf([(Image.new("RGB",(10,10)),(8.5,13))],
                                Path(td)/"invalid.pdf",preset="invalid")


if __name__=="__main__":
    unittest.main()
