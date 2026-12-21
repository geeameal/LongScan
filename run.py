import sys

def smoke_test():
    """Check that the packaged PDF renderer and writer actually load and work."""
    import tempfile
    import io
    import importlib.util
    from pathlib import Path
    from PIL import Image
    from longscan import core, naps2, app
    # Initialize the bundled image codecs and exercise encoding/decoding.
    Image.init()
    for module in ("PIL._avif", "PIL._webp"):
        if importlib.util.find_spec(module) is not None:
            __import__(module)
    for codec in ("PNG", "JPEG", "TIFF", "BMP", "WEBP"):
        buf = io.BytesIO()
        Image.new("RGB", (85, 130), "white").save(buf, format=codec)
        buf.seek(0)
        with Image.open(buf) as loaded:
            loaded.load()
            assert loaded.size == (85, 130)

    assert naps2.DRIVERS["TWAIN"] == "twain"
    with tempfile.TemporaryDirectory() as td:
        first = core.export_pdf([(Image.new("RGB",(85,130),"white"), (8.5,13))], Path(td)/"first.pdf")
        pages = core.import_pdf(first)
        assert len(pages) == 1
        assert pages[0][0].preview().size[0] > 0
        result = core.export_pdf(pages + pages, Path(td)/"combined.pdf")
        assert len(core.import_pdf(result)) == 2

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        try:
            smoke_test()
        except Exception:
            sys.exit(1)
    else:
        from longscan.app import main
        main()
