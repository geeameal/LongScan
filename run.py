import sys

def smoke_test():
    """Check that the packaged PDF renderer and writer actually load and work."""
    import tempfile
    import io
    import importlib.util
    from pathlib import Path
    from PIL import Image
    from longscan import core, naps2, app, updates, enhancement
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

    # Exercise new enhancement paths inside the packaged executable.
    demo = Image.new("RGB", (240, 360), (190,190,190))
    result = enhancement.review(demo, enhancement.ReviewOptions("Smart document",85,True,True))
    assert result.image.size == demo.size and not result.cropped
    assert result.image.getpixel((100,100))[0] > 225
    assert naps2.DRIVERS["TWAIN"] == "twain"
    assert updates.version_key("0.1.10") > updates.version_key("0.1.9")
    # Exercise the bundled cryptographic verification engine.
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key=Ed25519PrivateKey.generate()
    key.public_key().verify(key.sign(b"self-test"),b"self-test")
    with tempfile.TemporaryDirectory() as td:
        first = core.export_pdf([(Image.new("RGB",(85,130),"white"), (8.5,13))], Path(td)/"first.pdf")
        pages = core.import_pdf(first)
        assert len(pages) == 1
        assert pages[0][0].preview().size[0] > 0
        result = core.export_pdf(pages + pages, Path(td)/"combined.pdf",preset=list(core.EXPORT_PRESETS)[-1])
        assert len(core.import_pdf(result)) == 2

def ui_smoke_test():
    """Construct the real desktop interface and exercise comparison controls."""
    import tkinter as tk
    from PIL import Image
    from longscan.app import LongScanApp
    from longscan import core, enhancement, updates
    root = tk.Tk()
    root.withdraw()
    try:
        app = LongScanApp(root)
        root.update_idletasks()
        assert app.contact_link.cget("text")=="fb@geemeal.com"
        from unittest.mock import patch
        with patch("longscan.app.webbrowser.open",return_value=True) as launch:
            app._open_contact()
            launch.assert_called_once_with("mailto:fb@geemeal.com")
        labels=[app.update_menu.entrycget(i,"label") for i in range(app.update_menu.index("end")+1)
                if app.update_menu.type(i) in ("command","checkbutton")]
        assert all("roll back" not in label.lower() and "check automatically" not in label.lower() for label in labels)
        required=updates.Release("0.2.3","https://github.com","https://github.com",100,"0"*64,required=True,signed=True)
        app._set_required_update(required)
        assert not app._new_input_allowed() and all(str(b.cget("state"))=="disabled" for b in app.capture_buttons)
        app._set_required_update(None)
        assert app._new_input_allowed() and all(str(b.cget("state"))=="normal" for b in app.capture_buttons)
        assert tuple(app.export_quality_box.cget("values"))==tuple(core.EXPORT_PRESETS)
        original = Image.new("RGB", (160,240), (190,190,190))
        app._set_scan("Top",original)
        result = enhancement.review(original,app._token(single=True)[4])
        app.current = app.preview_image = result.image
        app.render_token = app._token(single=True)
        app.preview_original = original
        app.compare_button.configure(state="normal")
        app.toggle_compare()
        assert app._display_image() is original
        app.toggle_compare()
        assert app._display_image() is result.image
        app.clear_scans()
        assert app.preview_original is None
        assert not app.before_visible
    finally:
        root.destroy()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--ui-self-test":
        try:
            ui_smoke_test()
        except Exception:
            sys.exit(1)
    elif len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        try:
            if "--expected-version" in sys.argv:
                from longscan import __version__
                if sys.argv[sys.argv.index("--expected-version")+1] != __version__:
                    raise RuntimeError("Unexpected LongScan version")
            smoke_test()
        except Exception:
            sys.exit(1)
    else:
        from longscan import __version__, updates
        if updates.portable_available() and "--ignore-managed" not in sys.argv:
            try:
                if updates.redirect_if_needed(__version__,sys.executable,updates.data_root()):
                    sys.exit(0)
            except Exception:
                # Update-state problems must never stop offline scanning.
                pass
        from longscan.app import main
        main()
