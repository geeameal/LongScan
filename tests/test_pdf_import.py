import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from longscan import core

class PDFImportTests(unittest.TestCase):
    def test_append_to_four_page_scanned_pdf(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            pages = []
            for i, color in enumerate(("red", "green", "blue", "orange")):
                image = Image.new("RGB", (170,260), "white")
                ImageDraw.Draw(image).rectangle((30,30,100,100), fill=color)
                pages.append((image, (8.5,13)))
            source = core.export_pdf(pages, directory/"original.pdf")
            original = PdfReader(source)
            old_image_data = [p.images[0].data for p in original.pages]
            imported = core.import_pdf(source)
            self.assertEqual(len(imported),4)
            self.assertEqual(imported[0][1], (8.5,13))
            preview = imported[0][0].preview()
            self.assertEqual(preview.mode, "RGB")
            self.assertGreater(preview.height,preview.width)
            # Moving or deleting the original file does not break the session.
            source.unlink()
            result = core.export_pdf(imported + [(Image.new("RGB",(200,300),"white"),(8.5,14))], directory/"appended.pdf")
            output = PdfReader(result)
            self.assertEqual(len(output.pages),5)
            self.assertEqual([p.images[0].data for p in output.pages[:4]], old_image_data)
            self.assertEqual(float(output.pages[4].mediabox.height),1008)

    def test_preserves_text_rotations_and_reordered_pages(self):
        with tempfile.TemporaryDirectory() as td:
            directory=Path(td)
            source=directory/"text.pdf"
            pdf=canvas.Canvas(str(source), pagesize=(612,936))
            pdf.drawString(30,100,"FIRST PDF PAGE");pdf.showPage()
            pdf.setPageSize((612,792))
            pdf.drawString(30,100,"SECOND PDF PAGE");pdf.showPage();pdf.save()
            original=PdfReader(source)
            writer=PdfWriter()
            writer.add_page(original.pages[0])
            writer.add_page(original.pages[1]).rotate(90)
            rotated=directory/"rotated.pdf";writer.write(rotated)
            pages=core.import_pdf(rotated)
            self.assertAlmostEqual(pages[1][1][0],11)
            self.assertAlmostEqual(pages[1][1][1],8.5)
            result=core.export_pdf([pages[1],pages[0]], directory/"reordered.pdf")
            final=PdfReader(result)
            self.assertIn("SECOND PDF PAGE",final.pages[0].extract_text())
            self.assertEqual(final.pages[0].rotation,90)
            self.assertIn("FIRST PDF PAGE",final.pages[1].extract_text())

    def test_single_page_pdf_capture(self):
        with tempfile.TemporaryDirectory() as td:
            directory=Path(td)
            im=Image.new("RGB",(170,260),"white")
            single=core.export_pdf([(im,(8.5,13))],directory/"single.pdf")
            loaded=core.load_capture(single,200)
            self.assertEqual(loaded.size,(1700,2600))
            multi=core.export_pdf([(im,(8.5,13))]*2,directory/"multi.pdf")
            with self.assertRaisesRegex(ValueError,"single-page PDF"):
                core.load_capture(multi)

    def test_encrypted_pdf_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"encrypted.pdf"
            writer=PdfWriter();writer.add_blank_page(612,792)
            writer.encrypt("secret");writer.write(path)
            with self.assertRaisesRegex(ValueError,"Password-protected"):
                core.import_pdf(path)

if __name__=="__main__":
    unittest.main()
