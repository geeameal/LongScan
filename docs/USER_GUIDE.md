# LongScan: illustrated user guide

LongScan combines overlapping scans of a single long sheet into a full-page image and exports one or more pages to PDF. This guide describes **LongScan v0.1.2 for Windows**.

## 1. Download and open

1. Open the repository's [Actions builds](https://github.com/geeameal/LongScan/actions).
2. Select the latest successful **Build LongScan for Windows** run, checking that it is for v0.1.2 or newer.
3. Scroll down to **Artifacts** and download **LongScan-Windows**. Sign in to GitHub if required.
4. Extract the ZIP file, then open **LongScan.exe**. The executable is currently unsigned; use only this repository's build or build from source.

Install the manufacturer's Windows **scanner driver** beforehand. A working Wi-Fi printing driver alone does not guarantee scanning support.

## 2. Connect and choose your paper

![Illustrated workspace showing the scanner selector, capture buttons, alignment, PDF import and export controls](images/workspace-guide.png)

*Illustrated controls, not an exact screenshot. The left panel may need scrolling on smaller screens.*

1. Turn on your flatbed scanner. Connect via USB or the same local Wi-Fi network as your Windows computer.
2. Click **Discover scanners**, then choose your device in the dropdown. A Windows-driver device is labeled **[WIA]**.
3. Set **DPI** to **300** as a practical starting point.
4. Select the size you want in the PDF under **1. Paper**. For Philippine long bond paper select **Long bond (8.5 x 13 in)**. For US legal paper select **Legal (8.5 x 14 in)**. These are output sizes, not changes to the glass scan area.

**If your scanner is not detected:** confirm that the scanner works in its own manufacturer's scanning utility. You may try **Check local IP** with the scanner's private IP address if it supports eSCL/AirScan (experimental). Otherwise use the manufacturer's application and import the two saved images. This fallback works without direct scanner detection.

## 3. Scan the top part of a long sheet

![Two illustrated positions of a 13-inch sheet on an 11.7-inch flatbed, with a large overlapping area](images/two-pass-placement.png)

1. Place the document face down on your scanner, following its orientation marker. The upper edge and most of the sheet should fit inside the glass.
2. Keep the long edge straight against the guide; the remaining bottom portion can extend beyond the scan area. Do not force the lid or fold the document.
3. In **2. Capture overlapping scans**, click **Scan** beside **Top** and confirm the prompt. Wait until Top shows **Loaded**.

## 4. Scan the bottom part

1. Slide that same sheet along the glass, without flipping or rotating it, until its bottom edge is inside the scan area. Keep the same side aligned with the guide.
2. Keep a large overlap containing identifiable text or lines; do not scan two non-overlapping halves. For a 13-inch sheet and an 11.7-inch scan area, the theoretical overlap is about 10.4 inches.
3. Click **Scan** beside **Bottom** and wait for it to load. Use the same DPI and scan area as the first pass.

If you used another scanning app, choose **Import** beside Top and Bottom to load the corresponding images. Use **Rotate 90°** to correct the image orientation if necessary.

## 5. Align and improve the scan

1. Click **Auto-align scans**. LongScan estimates the overlap and combines the two scans.
2. Inspect the page preview. Check borders, text, signatures and stamps — especially near the join. A high match score is not a guarantee.
3. If the alignment is incorrect, adjust **X offset (px)** and **Y (px)**, then click **Update preview**. X controls horizontal position and Y controls vertical shift of the bottom scan. A badly skewed document is better rescanned.
4. Choose an enhancement from the dropdown and click **Update preview**.

![Real Clean document filter output on a synthetic sample document with an artificially uneven background](images/enhancement-comparison.jpg)

| Filter | Intended use |
| --- | --- |
| **Clean document** (default) | Whiter paper, reduced uneven shading, darker text, with soft protection of colored ink and photos. |
| **Original** | Keep the stitched image without enhancement; good when faint marks or precise colors matter. |
| **Gentle contrast** | Modest global contrast adjustment. |
| **Grayscale** | Monochrome tones without color. |
| **Black and white** | High-contrast text; can lose faint ink, photos or stamps. |

Double-click the preview or use **Preview at full size** to examine details. Never rely on an enhancement to recreate missing information. For official or signed forms, compare with the original and switch to **Original** if any faint mark is lost. Results vary with source quality.

## 6. Add pages to one PDF

When you are satisfied with the current stitched page, click **Add stitched page**, then confirm that you checked the whole preview. The page is added under **PDF pages** and the current capture slots are cleared, ready for your next sheet.

For a four-page long-bond document:

| Physical sheet | Action |
| --- | --- |
| Page 1 | Scan Top → Scan Bottom → Auto-align → review → Add stitched page |
| Page 2 | Repeat for the second sheet |
| Page 3 | Repeat for the third sheet |
| Page 4 | Repeat for the fourth sheet |

You should now see **PDF pages (4)**. Scroll the page list if needed. For documents that fit completely on the glass, capture the entire sheet in **Top**, select its correct paper size and click **Add top only**. Do not use this for a clipped long sheet.

Select a queued page to review it, **Move up** or **Move down** to reorder it, or **Remove** to delete it from the queue. If a paper is missing its bottom, remove it and rescan.

Click **Export PDF** once, choose the filename and folder, then open the finished PDF to verify all four pages. The page queue lives in memory; export before closing LongScan.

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
| Device does not appear | Install the scanner driver, test the manufacturer's software, then Discover scanners. Use image import if needed. |
| Duplicate or missing lines | Reposition the sheet with more overlap, use the same DPI, rotate if needed, or adjust X/Y and review again. |
| Uneven brightness or visible seam | Try Clean document; compare with Original and re-scan if content is unclear. |
| Bottom of a long page missing | Check you used both passes and Add stitched page rather than Add top only. |
| Output has incorrect physical dimensions | Select the actual paper size before adding each scanned page. |
| PDF list shows only some pages | Scroll the list; check the total page count in its heading. |
| Existing PDF fails to import | Try a valid, unlocked copy. Password-protected PDFs are not supported. |

LongScan cannot scan a sheet wider than the scanner's effective scan area in one widthwise pass, and the current stitcher supports two vertically overlapping scans per page. No OCR is included.

For compatibility reports, include model, Windows version, driver, USB/Wi-Fi and the observed error. Do not share private scans, identity documents or network addresses. [Report an issue](https://github.com/geeameal/LongScan/issues).

[Back to LongScan README](../README.md)
