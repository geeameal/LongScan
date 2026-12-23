# LongScan

**Scan beyond your scanner's limits.**

By Jay Amiel Ajoc · [fb@geemeal.com](mailto:fb@geemeal.com)

LongScan is a free, software-only Windows desktop app designed for stitching two overlapping flatbed scans into a complete long-format document. It was conceived for users of A4 scanners who need to scan Philippine long bond paper (8.5 × 13 inches), US legal (8.5 × 14 inches), and other formats without buying new hardware.

## v0.2.3 – Mandatory signed update rollout

This release sets the signed minimum supported version to 0.2.3, so v0.2.2 clients pause new scans and imports after verifying the required update. Existing work can still be reviewed and exported. The scanning and PDF features are unchanged.

- Local Windows Image Acquisition (WIA) scanner detection and scanning, using your installed vendor scanner driver.
- Local eSCL/AirScan discovery via mDNS and manual private IPv4 address checks (experimental). No broad network port sweep.
- Optional NAPS2 bridge for TWAIN, WIA and eSCL scanning (experimental; requires a separate NAPS2 installation).
- Import JPEG, PNG, TIFF, BMP, WebP or single-page PDF captures from other scanning apps, without direct device access.
- Two-pass image alignment using overlapping text and line patterns; automatic matching plus manual X/Y pixel offsets.
- Smart document filter for stronger shadow correction, adjustable enhancement intensity, and original/enhanced comparison. The earlier Clean document filter remains available.
- Optional paper-edge cropping and straightening with conservative detection, plus manual 90° rotation. Geometry tools never run automatically unless enabled.
- Review, page ordering, and multipage PDF export with standard or custom paper sizes.
- Import an existing PDF, append more scans or PDFs, and export a new combined document without recompressing imported pages.
- Local processing: no account, telemetry, or document upload.
- Publisher-signed update manifests, startup and daily checks, and a minimum supported version for essential updates. New captures and imports pause only after a verified mandatory update is detected; existing work remains exportable. Optional administrator update policy.
- PDF export quality presets: High, Balanced and Small file. Imported PDF pages remain unchanged.

**Physically tested:** Epson L3160 Series over Wi-Fi via WIA (initial version). Other Epson models and other brands, including Brother, Canon and HP, have not yet been physically tested. LongScan is designed to work across brands through standard scanner interfaces, but neither driver availability nor direct scanning on any particular untested model is guaranteed. It does not replace a dedicated long-document scanner, increase the glass size or recover unseen content. It helps you get more use out of an existing flatbed by stitching captures.

### Compatibility options

| Method | Requirements | Status |
| --- | --- | --- |
| Built-in WIA | Installed Windows scanner driver, USB or supported Wi-Fi | Epson L3160 Wi-Fi scan and stitch tested |
| Built-in eSCL / AirScan | Compatible scanner on the local network | Experimental; mocked tests only |
| NAPS2 bridge (TWAIN / WIA / eSCL) | Separately installed [NAPS2](https://www.naps2.com/) and a compatible scanner driver if required | Experimental; mocked CLI tests only |
| Manual import | Two overlapping images or individual single-page PDFs of the same sheet made using any scan utility | Brand-independent input; automated processing tests |

If automatic detection fails, use **Find more (NAPS2)** or capture both portions in your usual scanner software and import them. See the [compatibility instructions](docs/USER_GUIDE.md#2-connect-and-choose-your-paper) for driver setup and troubleshooting. NAPS2 is an independent project; its software and drivers are not bundled with LongScan. No manufacturer affiliation is implied.

## Download / run

Download [**LongScan-Windows.zip**](https://github.com/geeameal/LongScan/releases/latest/download/LongScan-Windows.zip) from the latest GitHub release. **Extract the entire ZIP** with Windows Extract All. Open the extracted `LongScan` folder and launch `LongScan.exe`. Keep the `_internal` folder beside the executable. v0.1.4 and later use a portable folder instead of a self-extracting executable to avoid the startup extraction error reported for v0.1.3. If a release is still being built, check [Actions](https://github.com/geeameal/LongScan/actions) for the latest successful Windows artifact (GitHub sign-in may be required for artifacts); extract the enclosed portable ZIP as well. The Windows executable is not Authenticode-signed. Official release ZIPs include a publisher-signed update manifest from v0.2.2 onward; use the Releases download or inspect/build the source yourself.

Alternatively, install Python 3.11 (64-bit), download/clone this repo, then double-click `start.bat`. Or run:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

If your printer is connected via Wi-Fi, install the manufacturer's **scanner driver**, not just the printing driver. Confirm scanning works in Windows Scan or the manufacturer's scanning utility before testing LongScan.

## Updates and enterprise deployment

Starting with v0.2.2, the portable Windows app checks for signed stable releases on startup and daily while open, subject to administrator policy. **Updates → Check for updates** checks on demand. Optional updates can be declined. If the signed minimum supported version is newer than the running version, new scans and imports pause until the update is installed; existing captures and queued pages can still be edited and exported. Export your current document before accepting a restart. If the check or installation fails, the app does not impose a scanning lock. Windows offline processing remains available. Older already-distributed copies cannot be remotely disabled.

Users of v0.1.4 or earlier must manually download and extract v0.1.5 or later once. The permanent ZIP download link above stays unchanged across releases. The original updater-aware executable acts as a launcher for later managed versions.

See the [update and administrator guide](docs/UPDATES.md) for policy, integrity verification, per-user storage, offline deployment, and recovery. The updater verifies a pinned Ed25519 publisher signature, HTTPS downloads and SHA-256 checksums. v0.2.2 is the trust bridge from earlier copies; the Windows executable itself is not Authenticode-signed.

## Illustrated quick start

Follow the [complete illustrated user guide](docs/USER_GUIDE.md) for installation, scanner connection, paper positions, alignment, PDF export, reopening existing PDFs and troubleshooting.

![Workspace guide with the main LongScan controls](docs/images/workspace-guide.png)

1. Click **Discover scanners** and select your scanner. Use 300 DPI as a starting point. If necessary try **Find more (NAPS2)**, or import scans from another scanner utility.
2. Select your output paper size, e.g. **Long bond (8.5 x 13 in)**.
3. Scan **Top** with the top edge inside the glass; slide the same sheet to capture **Bottom**, keeping ample overlap and the same DPI.

![How to slide a long sheet between the two flatbed scans](docs/images/two-pass-placement.png)

4. Click **Auto-align scans**. Inspect the join and every mark, adjust X/Y if necessary and choose **Update preview**.
5. Select **Smart document** (or another filter), adjust **Strength (%)**, optionally enable **Auto crop** and **Straighten**, then click **Update preview**. Use **Show original / Show enhanced** to inspect changes and double-click for full-size review. Disable geometry tools or reduce strength if any mark is lost.

![Before and after of the actual Clean document filter on a synthetic sample](docs/images/enhancement-comparison.jpg)

6. Click **Add stitched page** to put the reviewed page in the queue. Repeat for every sheet. For a whole page that fits the glass, use **Top**, click **Update preview** (or click **Add top only** once to prepare it), inspect, and click **Add top only** to confirm and queue the page.
7. Confirm the queue count, reorder if needed, select **PDF quality**, and click **Export PDF** once to save all queued pages. High keeps original capture resolution (JPEG quality 92); Balanced caps effective resolution at 200 DPI (quality 82); Small file caps resolution at 150 DPI (quality 65). Imported PDF pages are not resized or recompressed. Choose High for fine print, signatures, and archival scans.

### Add new pages to an existing PDF

Click **Import PDF** above the PDF page list, choose an existing PDF, then scan and add more sheets (or import another PDF). Reorder pages if needed and click **Export PDF**, preferably saving under a new filename. For example, four imported pages plus two newly scanned pages become one six-page PDF. Imported pages are copied without rendering or JPEG recompression; any existing selectable text and page rotations are retained. Password-protected files require an unlocked copy. The export is a new PDF and does not preserve digital signatures or guarantee document-wide features such as bookmarks or interactive forms.

### Current limitations

- Two scans per long page. Documents requiring three or more passes are not supported yet.
- The auto-alignment algorithm estimates translation, not arbitrary perspective or large skew. Keep the paper flat and straight, and use the same resolution. Blank or repetitive forms may need manual adjustment. Optional post-stitch straightening corrects small, consistent angles up to 7°. It is not a perspective or seam repair tool.
- Optional cropping only trims a padded rectangular boundary when a contrasting paper outline is visible on all four sides. Flatbed white-on-white scans and partly clipped sheets may be left unchanged. Both geometry tools are off by default; review before queuing.
- A local eSCL IP check only works if the scanner actually exposes eSCL; some printers use other Wi-Fi protocols. HTTPS devices require a trusted certificate. USB and proprietary Wi-Fi devices may instead need their WIA driver.
- Newly scanned pages are images, not OCR-searchable text. Imported PDF pages retain their existing text; no digital signature or certification is created.
- The page queue is held in memory. Export before closing LongScan.
- Broader scanner compatibility and the newest Windows executable need field testing. Automated tests use synthetic non-personal documents and mock network responses.

## Reporting scanner compatibility

Please open an issue with your scanner make/model, Windows version, connection type (USB/Wi-Fi), installed driver, DPI, whether WIA/eSCL/NAPS2 discovery works, and whether scan/stitch succeed. Include error messages, but **do not upload personal documents, ID scans, IP addresses, or credentials**.

## Development

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m PyInstaller --noconfirm --clean --onedir --windowed --name LongScan --hidden-import=win32com.client --hidden-import=pythoncom --hidden-import=pywintypes --collect-all=cv2 --collect-all=pypdfium2 --collect-all=pypdfium2_raw run.py
```

- `longscan/core.py`: image registration, stitching, PDF import and export
- `longscan/scanners.py`: WIA and experimental eSCL adapters
- `longscan/naps2.py`: optional NAPS2 CLI adapter, including TWAIN
- `longscan/app.py`: Tkinter desktop UI
- `longscan/enhancement.py`: conservative crop, deskew and comparison review
- `longscan/updates.py`: release checking, portable update verification and failure recovery
- `tests/`: synthetic algorithm and mocked-provider tests

Roadmap: hardware validation, wider Windows driver support, fine skew correction, OCR, Authenticode-signed Windows installer, and later Android compatibility.

MIT licensed. Use of scanner brands here indicates intended compatibility, not affiliation or endorsement.
