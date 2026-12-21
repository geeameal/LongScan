# LongScan

**Scan beyond your scanner's limits.**

LongScan is a free, software-only Windows desktop app designed for stitching two overlapping flatbed scans into a complete long-format document. It was conceived for users of A4 scanners who need to scan Philippine long bond paper (8.5 × 13 inches), US legal (8.5 × 14 inches), and other formats without buying new hardware.

## v0.1.1 – improved document enhancement

- Local Windows Image Acquisition (WIA) scanner detection and scanning, using your installed vendor scanner driver.
- Local eSCL/AirScan discovery via mDNS and manual private IPv4 address checks (experimental). No broad network port sweep.
- Import JPEG, PNG, TIFF, BMP or WebP images from any scanner or scanning app.
- Two-pass image alignment using overlapping text and line patterns; automatic matching plus manual X/Y pixel offsets.
- Rotation, default locally corrected Clean document filter, Gentle contrast, original color, grayscale, and black-and-white options.
- Full-resolution review, page ordering, and multipage PDF export with standard or custom paper sizes.
- Local processing: no account, telemetry, or cloud upload.

**Compatibility is not yet certified on any physical scanner.** Epson Wi-Fi is the initial hardware test target. WIA relies on a compatible Windows scanner driver and may work with Epson, Brother, Canon, HP and others, but specific devices, driver settings, and network protocols differ. eSCL is an experimental alternative, not the same as the proprietary Epson Scan protocol. If your scanner is not found or its driver rejects a scan, use the manufacturer's software to save two images and import them. TWAIN and direct vendor-specific protocol support are planned. This software cannot enlarge a scanner's physical sensor.

## Download / run

Go to [Actions](https://github.com/geeameal/LongScan/actions), open the latest successful **Build LongScan for Windows** run, and download the **LongScan-Windows** artifact. Unzip it and open `LongScan.exe`. A GitHub account may be needed to download workflow artifacts. The initial executable is unsigned; use builds from this repository or inspect/build the source yourself.

Alternatively, install Python 3.11 (64-bit), download/clone this repo, then double-click `start.bat`. Or run:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

If your printer is connected via Wi-Fi, install the manufacturer's **scanner driver**, not just the printing driver. Confirm scanning works in Windows Scan or the manufacturer's scanning utility before testing LongScan.

## How to use

1. Open LongScan. Discover installed scanners and LAN AirScan advertisements, or enter your scanner's local IP address to check for eSCL support. Select 300 DPI (recommended).
2. Select the target paper size. Choose custom dimensions if necessary.
3. Place the upper part of the physical sheet against the scanner guide. Scan **Top** or import the image.
4. Slide the paper so the bottom edge is on the glass, keeping its orientation and a large overlapping section. Scan **Bottom** at the same resolution/scan area (or import the image).
5. Choose **Auto-align scans**. Verify that text, lines, signatures, and stamps crossing the overlap have neither disappeared nor been duplicated. If uncertain, adjust X/Y pixel offsets and select **Update preview**. Double-click the preview to examine it at full resolution. Rotate either scan if needed.
6. Choose the desired enhancement. Clean document corrects uneven paper lighting and increases text contrast, with soft protection for colored ink and photographic areas. Original gives unaltered pixels; Gentle contrast offers the previous modest global contrast. For signed or stamped official documents, always compare against the original document and use Original if faint marks become unclear.
7. Add the reviewed page. Repeat for the rest of your document, then reorder and export the PDF.

For example, two scans of a 13-inch sheet using an 11.7-inch scanner may share approximately 10.4 inches of content. Aligning the overlap is essential. Do not use aggressive panorama blending for official documents.

### Current limitations

- Two scans per long page. Documents requiring three or more passes are not supported yet.
- The auto-alignment algorithm estimates translation, not arbitrary perspective or large skew. Keep the paper flat and straight, and use the same resolution. Blank or repetitive forms may need manual adjustment.
- A local eSCL IP check only works if the scanner actually exposes eSCL; some printers use other Wi-Fi protocols. HTTPS devices require a trusted certificate. USB and proprietary Wi-Fi devices may instead need their WIA driver.
- Output PDFs contain scanned images, not searchable OCR text; no digital signature or certification is created.
- Physical device compatibility and Windows executable runtime will need field testing. Automated tests use synthetic non-personal documents and mock network responses.

## Reporting scanner compatibility

Please open an issue with your scanner make/model, Windows version, connection type (USB/Wi-Fi), installed driver, DPI, whether WIA/eSCL discovery works, and whether scan/stitch succeed. Include error messages, but **do not upload personal documents, ID scans, IP addresses, or credentials**.

## Development

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m PyInstaller --noconfirm --clean --onefile --windowed --name LongScan --hidden-import=win32com.client --hidden-import=pythoncom --hidden-import=pywintypes --collect-all=cv2 run.py
```

- `longscan/core.py`: image registration, stitching and PDF export
- `longscan/scanners.py`: WIA and experimental eSCL adapters
- `longscan/app.py`: Tkinter desktop UI
- `tests/`: synthetic algorithm and mocked-provider tests

Roadmap: hardware validation, wider Windows driver support, fine skew correction, OCR, signed installer, and later Android compatibility.

MIT licensed. Use of scanner brands here indicates intended compatibility, not affiliation or endorsement.
