# LongScan: illustrated user guide

LongScan combines overlapping scans of a single long sheet into a full-page image and exports one or more pages to PDF. This guide describes **LongScan v0.2.2 for Windows**.

## 1. Download and open

1. Open [the latest release](https://github.com/geeameal/LongScan/releases/latest).
2. Download **LongScan-Windows.zip** from the release's Assets.
3. Right-click the ZIP and choose **Extract All**. Open the extracted **LongScan** folder, then open **LongScan.exe**. Keep **_internal** beside the executable; do not copy the EXE alone or launch it from inside the ZIP. The Windows executable is not Authenticode-signed; use only official releases or build from source.

The portable package avoids startup self-extraction. If v0.1.3 reported a decompression error, download the latest portable release instead. An optional SHA-256 checksum is provided in the release Assets to verify the downloaded ZIP.

If the release is not yet available, open [Actions builds](https://github.com/geeameal/LongScan/actions), select the latest successful Windows build, and download its **LongScan-Windows** artifact and then extract the enclosed portable ZIP. You may need to sign in for an Actions artifact.

Install the manufacturer's Windows **scanner driver** beforehand. A working Wi-Fi printing driver alone does not guarantee scanning support.

**Keeping LongScan up to date:** In v0.1.5 or later, open **Updates → Check for updates**. In v0.2.2 and later, automatic checks verify the publisher signature. Optional updates can be declined; a verified mandatory update pauses new captures and imports until updated, but existing work can still be exported. Export your work before accepting a restart. See the [update and administrator guide](UPDATES.md). Older versions require a one-time manual download.

## 2. Connect and choose your paper

![Illustrated workspace showing the scanner selector, capture buttons, alignment, PDF import and export controls](images/workspace-guide.png)

*Illustrated core controls, not an exact screenshot. v0.1.3 also includes an optional NAPS2 bridge in the Scanner panel. The left panel may need scrolling on smaller screens.*

1. Turn on your flatbed scanner. Connect via USB or the same local Wi-Fi network as your Windows computer.
2. Click **Discover scanners**, then choose your device in the dropdown. A Windows-driver device is labeled **[WIA]**.
3. Set **DPI** to **300** as a practical starting point.
4. Select the size you want in the PDF under **1. Paper**. For Philippine long bond paper select **Long bond (8.5 x 13 in)**. For US legal paper select **Legal (8.5 x 14 in)**. These are output sizes, not changes to the glass scan area.

### If your scanner is not detected

First confirm the manufacturer's scanning utility can actually scan. A printing-only driver cannot enable scanning.

- For compatible network scanners, try **Check local IP** with the scanner's private IPv4 address (eSCL/AirScan beta).
- For additional driver support, install [NAPS2](https://www.naps2.com/) separately from its official website and verify that your scanner works there. In LongScan, select **TWAIN**, **WIA** or **eSCL** in the dropdown beside **Find more (NAPS2)**, then click the button. If prompted, pick the installed `NAPS2.Console.exe` file. Pick a discovered device in LongScan's scanner dropdown.
- Choose **NAPS2 scan area** based on the real platen dimensions. A4 is 210 × 297 mm; some flatbeds allow 8.5 × 11.7 inches, Letter or Legal instead. Do not request a larger area than the hardware supports. Use the same area, orientation and DPI for both passes.
- If the bridge doesn't detect or scan from your device, use any scanner software you already have: save the top and bottom portions separately as PNG, JPEG, TIFF, BMP, WebP or individual single-page PDFs, then choose **Import** in the respective Top and Bottom rows. No direct scanner connection is required for this method.

The bridge is optional and experimental. It invokes NAPS2's [documented command-line interface](https://www.naps2.com/doc/command-line) locally and does not bundle or install NAPS2. Some drivers may still require their own software or have different capabilities. The only physically tested model is Epson L3160 over Wi-Fi via WIA (initial release). All other models remain unverified.

## 3. Scan the top part of a long sheet

![Two illustrated positions of a 13-inch sheet on an 11.7-inch flatbed, with a large overlapping area](images/two-pass-placement.png)

1. Place the document face down on your scanner, following its orientation marker. The upper edge and most of the sheet should fit inside the glass.
2. Keep the long edge straight against the guide; the remaining bottom portion can extend beyond the scan area. Do not force the lid or fold the document.
3. In **2. Capture overlapping scans**, click **Scan** beside **Top** and confirm the prompt. Wait until Top shows **Loaded**.

## 4. Scan the bottom part

1. Slide that same sheet along the glass, without flipping or rotating it, until its bottom edge is inside the scan area. Keep the same side aligned with the guide.
2. Keep a large overlap containing identifiable text or lines; do not scan two non-overlapping halves. For a 13-inch sheet and an 11.7-inch scan area, the theoretical overlap is about 10.4 inches.
3. Click **Scan** beside **Bottom** and wait for it to load. Use the same DPI and scan area as the first pass.

If you used another scanning app, choose **Import** beside Top and Bottom to load the corresponding images or single-page PDFs. Single-page PDFs are rendered at the selected DPI for stitching; use the same DPI for both. Choose **Import PDF** in the PDF pages panel instead if you want to append a complete existing document. Use **Rotate 90°** to correct the image orientation if necessary.

## 5. Align and improve the scan

1. Click **Auto-align scans**. LongScan estimates the overlap and combines the two scans.
2. Inspect the page preview. Check borders, text, signatures and stamps — especially near the join. A high match score is not a guarantee.
3. If the alignment is incorrect, adjust **X offset (px)** and **Y (px)**, then click **Update preview**. X controls horizontal position and Y controls vertical shift of the bottom scan. A badly skewed document is better rescanned.
4. Choose a filter from the dropdown, set **Strength (%)** (0 is unfiltered, 100 is the full filter), then click **Update preview**.
5. If all four paper edges appear against a darker background, try **Auto crop**. **Straighten** can correct small rotations when several lines agree. Both are optional and start switched off. Click **Update preview** again; check the status for whether correction was applied or skipped.
6. Click **Show original** and **Show enhanced** to compare the raw stitched image with the enhanced result. Review the full page, including edges, colored ink, photos and the join.

![Real Clean document filter output on a synthetic sample document with an artificially uneven background](images/enhancement-comparison.jpg)

| Filter | Intended use |
| --- | --- |
| **Clean document** | Whiter paper, reduced uneven shading, darker text, with soft protection of colored ink and photos. |
| **Smart document** | Default: stronger correction of shadows and neutral paper cast, with color and dense image protection. Reduce strength for faint marks. |
| **Original** | Keep the stitched image without enhancement; good when faint marks or precise colors matter. |
| **Gentle contrast** | Modest global contrast adjustment. |
| **Grayscale** | Monochrome tones without color. |
| **Black and white** | High-contrast text; can lose faint ink, photos or stamps. |

Double-click the preview or use **Preview at full size** to examine details. Never rely on an enhancement to recreate missing information. For official or signed forms, compare with the original and switch to **Original** if any faint mark is lost. Turn off Auto crop and Straighten for an unchanged geometry. Cropping cannot discover missing paper outside the captured area, and straightening cannot fix relative skew between the two individual scans. Results vary with source quality.

## 6. Add pages to one PDF

When you are satisfied with the current stitched page, click **Add stitched page**, then confirm that you checked the whole preview. The page is added under **PDF pages** and the current capture slots are cleared, ready for your next sheet.

For a four-page long-bond document:

| Physical sheet | Action |
| --- | --- |
| Page 1 | Scan Top → Scan Bottom → Auto-align → review → Add stitched page |
| Page 2 | Repeat for the second sheet |
| Page 3 | Repeat for the third sheet |
| Page 4 | Repeat for the fourth sheet |

You should now see **PDF pages (4)**. Scroll the page list if needed. For documents that fit completely on the glass, capture the entire sheet in **Top**, select its correct paper size, click **Update preview**, inspect the enhanced preview and click **Add top only**. If both captures are present, the first click of **Add top only** prepares a single-scan preview; review it and click again to queue it. Do not use this for a clipped long sheet.

Select a queued page to review it, **Move up** or **Move down** to reorder it, or **Remove** to delete it from the queue. If a paper is missing its bottom, remove it and rescan.

Choose **PDF quality**: High quality (original resolution), Balanced (up to 200 DPI), or Small file (up to 150 DPI). Smaller presets use stronger JPEG compression and downsample only new scans when necessary. Imported PDF pages are copied unchanged. Click **Export PDF** once, choose the filename and folder, then open the finished PDF to verify all four pages and see the reported file size. Choose High for documents with very small text, stamps or signatures. The page queue lives in memory; export before closing LongScan.

## 7. Reopen a PDF and append additional pages (v0.1.2+)

1. Open LongScan and click **Import PDF** next to the **PDF pages** heading.
2. Choose your existing PDF, such as a four-page document you previously exported.
3. The original four pages appear in the queue, with their sizes preserved. Click a page to review it.
4. Scan your additional sheets using the same workflow and click **Add stitched page** after each review. Or click **Import PDF** again to append a second PDF.
5. Reorder or remove pages if necessary, then click **Export PDF**. Choose a new filename so the original file remains available.

**Example:** Import a four-page PDF + scan two more sheets = export a six-page PDF.

Imported pages are copied as PDF page objects rather than scanned again or JPEG-recompressed. Existing selectable text and page rotations are retained; new scan pages are stored as images. Previewing an imported page renders it for display only. This is a new PDF; document-wide bookmarks, form behavior and digital signatures are not guaranteed to survive. Encrypted PDFs require an unlocked copy.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| Device does not appear | Install the scanner driver, test the manufacturer's software, then Discover scanners. Try the optional NAPS2 bridge or import saved scans. |
| NAPS2 rejects the scan area | Select the true glass area under NAPS2 scan area. Keep both passes identical. |
| Duplicate or missing lines | Reposition the sheet with more overlap, use the same DPI, rotate if needed, or adjust X/Y and review again. |
| Uneven brightness or visible seam | Try Clean document; compare with Original and re-scan if content is unclear. |
| Bottom of a long page missing | Check you used both passes and Add stitched page rather than Add top only. |
| Output has incorrect physical dimensions | Select the actual paper size before adding each scanned page. |
| PDF list shows only some pages | Scroll the list; check the total page count in its heading. |
| Existing PDF fails to import | Try a valid, unlocked copy. Password-protected PDFs are not supported. |

LongScan cannot scan a sheet wider than the scanner's effective scan area in one widthwise pass, and the current stitcher supports two vertically overlapping scans per page. No OCR is included.

For compatibility reports, include model, Windows version, driver, USB/Wi-Fi and the observed error. Do not share private scans, identity documents or network addresses. [Report an issue](https://github.com/geeameal/LongScan/issues).

[Back to LongScan README](../README.md)
