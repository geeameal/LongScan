"""LongScan desktop user interface."""
from pathlib import Path
import queue
import sys
import time
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageTk

from . import __version__
from . import core, scanners, naps2, updates, enhancement

BG="#eef2f7"
NAVY="#152940"
BLUE="#2165c0"
WHITE="#ffffff"
MUTED="#526476"

class LongScanApp:
    def __init__(self, root):
        self.root=root
        root.title(f"LongScan {__version__}")
        root.geometry("1190x820")
        root.minsize(900,690)
        root.configure(bg=BG)
        self.top=None; self.bottom=None; self.current=None
        self.preview_image=None; self.preview_photo=None
        self.preview_original=None; self.before_visible=False
        self.compare_label=tk.StringVar(value="Show original")
        self.pages=[]; self.devices=[]; self.busy=False
        self.q=queue.Queue(); self.alignment=None; self.render_token=None
        self.paper=tk.StringVar(value=next(iter(core.PAPER)))
        self.width=tk.StringVar(value="8.5"); self.height=tk.StringVar(value="13")
        self.dpi=tk.StringVar(value="300")
        self.device=tk.StringVar()
        self.address=tk.StringVar()
        self.bridge_console=None
        self.bridge_driver=tk.StringVar(value="TWAIN")
        self.bridge_area=tk.StringVar(value="8.5 × 11.7 in")
        self.dx=tk.StringVar(value="0"); self.dy=tk.StringVar(value="0")
        self.mode=tk.StringVar(value="Smart document")
        self.export_preset=tk.StringVar(value=next(iter(core.EXPORT_PRESETS)))
        self.intensity=tk.IntVar(value=85)
        self.auto_crop=tk.BooleanVar(value=False)
        self.auto_deskew=tk.BooleanVar(value=False)
        self.status=tk.StringVar(value="Ready. Select a scanner or import two overlapping scans.")
        self.match_status=tk.StringVar(value="Load the top and bottom scans.")
        self.top_status=tk.StringVar(value="Not loaded")
        self.bottom_status=tk.StringVar(value="Not loaded")
        self.preview_label=tk.StringVar(value="No page loaded")
        self.update_root=None
        self.update_results=queue.Queue()
        self.update_check_running=False
        self.pending_update=None
        self.required_update=None
        self.capture_buttons=[]
        self.required_text=tk.StringVar(value="")
        if updates.portable_available():
            try:
                self.update_root=updates.data_root()
            except Exception:
                self.update_root=None
        self._configure_style()
        self._build()
        self._build_update_menu()
        self.root.protocol("WM_DELETE_WINDOW", self._close_window)
        self.root.after(200,self._poll_updates)
        self.root.after(3000,lambda:self._auto_update_check(startup=True))
        self.root.after(100,self._poll)
        self.root.after(250,self.refresh)

    def _close_window(self):
        if getattr(self,"update_installing",False):
            messagebox.showinfo("Update in progress","Keep LongScan open while the new version is verified.",parent=self.root)
            return
        if self.required_update is not None and (self.pages or self.top is not None or self.bottom is not None):
            if not messagebox.askyesno("Exit LongScan","Unsaved scans or queued pages will be lost. Exit anyway?",parent=self.root):
                return
        self.root.destroy()

    def _build_update_menu(self):
        bar=tk.Menu(self.root)
        menu=tk.Menu(bar,tearoff=False)
        bar.add_cascade(label="Updates",menu=menu)
        menu.add_command(label="Check for updates",command=self._check_updates)
        menu.add_separator()
        menu.add_command(label="Update information",command=self._update_info)
        self.update_menu=menu
        self.root.configure(menu=bar)
        if self.update_root is None or updates.policy().mode=="disabled":
            menu.entryconfigure(0,state="disabled")

    def _update_info(self):
        rules=updates.policy()
        policy_description={"notify":"Automatic checks run on startup and periodically. Verified mandatory releases pause new scans; installation requires confirmation.",
                            "manual":"Administrator policy: manual checks only.",
                            "disabled":"Administrator policy: self-updates disabled."}[rules.mode]
        info=f"LongScan {__version__}\n\n{policy_description}"
        if rules.max_version:
            info+=f"\nApproved through version {rules.max_version}."
        info+="\n\nUpdates use the official GitHub Releases, a pinned Ed25519 publisher signature, SHA-256 verification, and a launch self-test. The Windows EXE is not Authenticode-signed."
        if self.update_root is None:
            info+="\n\nIn-app updates are available in the official portable Windows release when running as a standard (non-elevated) user."
        else:
            info+=f"\n\nManaged versions: {self.update_root / 'versions'}"
        messagebox.showinfo("LongScan updates",info,parent=self.root)

    def _auto_update_check(self,startup=False):
        self.root.after(3600000,self._auto_update_check)
        if self.update_root is not None:
            try:
                if updates.auto_due(self.update_root,startup=startup):
                    self._check_updates(automatic=True)
            except Exception:
                pass

    def _check_updates(self,automatic=False):
        if self.update_root is None:
            if not automatic:messagebox.showinfo("Updates","Use a portable Windows release to install updates.",parent=self.root)
            return
        rules=updates.policy()
        if rules.mode=="disabled" or (automatic and rules.mode!="notify"):return
        if self.update_check_running:
            if not automatic:messagebox.showinfo("Updates","An update check is already running.",parent=self.root)
            return
        if self.busy and not automatic:
            messagebox.showinfo("Updates","Wait for the current scan or PDF operation to finish first.",parent=self.root)
            return
        self.update_check_running=True
        root=self.update_root
        def worker():
            try:
                release=updates.check_update(__version__,rules)
                self.update_results.put((release,None,automatic))
            except Exception as exc:
                self.update_results.put((None,str(exc),automatic))
            finally:
                try:updates.update_settings(root,last_check=time.time())
                except Exception:pass
        threading.Thread(target=worker,daemon=True).start()
        if not automatic:self.status.set("Checking official LongScan releases…")

    def _poll_updates(self):
        try:
            while True:
                release,error,automatic=self.update_results.get_nowait()
                self.update_check_running=False
                if error:
                    self.pending_update=None
                    self._set_required_update(None)
                    if not automatic:self.status.set("Update check unavailable. Offline scanning is ready.")
                    if not automatic:messagebox.showwarning("Update check","Could not check for updates. LongScan still works offline.\n\n"+error,parent=self.root)
                elif release:
                    self._set_required_update(release if release.required and release.signed else None)
                    if not automatic:self.status.set("A new LongScan update is available.")
                    self.pending_update=release
                else:
                    self.pending_update=None
                    self._set_required_update(None)
                    if not automatic:
                        self.status.set("No newer approved stable release found.")
                        messagebox.showinfo("Updates","No newer approved stable release was found.",parent=self.root)
        except queue.Empty:pass
        if self.pending_update is not None and not self.busy:
            release=self.pending_update
            self.pending_update=None
            self._offer_update(release)
        self.root.after(250,self._poll_updates)

    def _set_required_update(self,release):
        # A lock is session-local, only after live verification. Offline/error
        # checks and failed installations cannot permanently disable scanning.
        if release is not None and not (release.required and release.signed):
            release=None
        self.required_update=release
        for button in self.capture_buttons:
            button.configure(state="disabled" if release else "normal")
        if release:
            self.required_text.set(f"LongScan {release.version} required. New scans paused; review and export existing work.")
            self.required_banner.pack(fill="x",padx=14,pady=(2,4),before=self.outer)
        else:
            self.required_banner.pack_forget()

    def _required_install(self):
        if self.required_update is not None and not self.busy:
            self._offer_update(self.required_update)

    def _new_input_allowed(self):
        if self.required_update is None:
            return True
        self.status.set("Update required: save existing pages and install the verified release.")
        return False

    def _safe_restart(self):
        if self.busy:
            messagebox.showinfo("Updates","Finish the current operation before restarting.",parent=self.root)
            return False
        if self.pages or self.top is not None or self.bottom is not None:
            return messagebox.askyesno("Save your work first",
              "Restarting closes the current scanning session. Have you exported every needed PDF and saved all needed scans?\n\nChoose No to return and export your work.",
              parent=self.root)
        return True

    def _offer_update(self,release):
        rules=updates.policy()
        if rules.mode=="disabled" or (rules.max_version and updates.version_key(release.version)>updates.version_key(rules.max_version)):
            self._set_required_update(None)
            return
        size=release.size/(1024*1024)
        title="LongScan update required" if release.required else "LongScan update available"
        details=("New captures and imports are paused. Choose No to finish reviewing and exporting existing work, then install the update or exit. " if release.required else "")
        if not messagebox.askyesno(title,
            f"LongScan {release.version} is available ({size:.0f} MB).\n\n{details}Download, verify publisher signature and restart into the new version? The current working copy is retained for recovery if installation fails.",
            parent=self.root):return
        if not self._safe_restart():return
        self.update_installing=True
        self._block_for_update()
        root,current_exe=self.update_root,Path(sys.executable)
        self._run("Downloading and verifying LongScan update; please wait…",
                  lambda:updates.install_and_launch(release,__version__,current_exe,root),
                  lambda _:self.root.destroy())

    def _block_for_update(self):
        # Modal grab prevents editing the scan queue during a confirmed restart.
        popup=tk.Toplevel(self.root)
        popup.title("LongScan update")
        popup.transient(self.root)
        popup.resizable(False,False)
        ttk.Label(popup,text="Verifying and starting LongScan…",padding=20).pack()
        ttk.Label(popup,text="Keep this window open until the update finishes.",padding=(20,0,20,20)).pack()
        popup.protocol("WM_DELETE_WINDOW",lambda:None)
        popup.grab_set()
        self.update_popup=popup

    def _configure_style(self):
        s=ttk.Style(); s.theme_use("clam")
        s.configure(".",font=("Segoe UI",10),background=BG,foreground=NAVY)
        s.configure("TFrame",background=BG)
        s.configure("Panel.TFrame",background=WHITE)
        s.configure("Panel.TLabel",background=WHITE,foreground=NAVY)
        s.configure("Small.TLabel",background=WHITE,foreground=MUTED,font=("Segoe UI",9))
        s.configure("Title.TLabel",background=BG,foreground=NAVY,font=("Segoe UI",24,"bold"))
        s.configure("Heading.TLabel",background=WHITE,foreground=NAVY,font=("Segoe UI",12,"bold"))
        s.configure("TButton",padding=(8,6))
        s.configure("Accent.TButton",background=BLUE,foreground=WHITE,borderwidth=0,font=("Segoe UI",10,"bold"))
        s.map("Accent.TButton",background=[("active","#1954a4"),("disabled","#9aa7b7")])
        s.configure("TCombobox",padding=4)
        s.configure("TEntry",padding=4)
        s.configure("TSpinbox",padding=4)

    def _open_contact(self,event=None):
        try:
            if webbrowser.open("mailto:fb@geemeal.com"):
                return
        except Exception:
            pass
        messagebox.showinfo("Contact LongScan","Email: fb@geemeal.com",parent=self.root)

    def _panel(self,parent,title):
        frame=ttk.Frame(parent,style="Panel.TFrame",padding=12)
        frame.pack(fill="x",pady=(0,8))
        ttk.Label(frame,text=title,style="Heading.TLabel").pack(anchor="w",pady=(0,6))
        return frame

    def _label(self,parent,text=None,var=None):
        return ttk.Label(parent,text=text,textvariable=var,style="Small.TLabel",wraplength=370)

    def _build(self):
        header=ttk.Frame(self.root,padding=(18,12,18,5)); header.pack(fill="x")
        ttk.Label(header,text="LongScan",style="Title.TLabel").pack(side="left")
        identity=ttk.Frame(header)
        identity.pack(side="left",padx=16)
        ttk.Label(identity,text="Scan beyond your scanner's limits",foreground=MUTED).pack(anchor="w")
        credit=ttk.Frame(identity)
        credit.pack(anchor="w")
        ttk.Label(credit,text="by Jay Amiel Ajoc",foreground=MUTED).pack(side="left")
        self.contact_link=ttk.Label(credit,text="fb@geemeal.com",foreground=BLUE,
                                    font=("Segoe UI",9,"underline"),cursor="hand2",takefocus=True)
        self.contact_link.pack(side="left",padx=(7,0))
        self.contact_link.bind("<Button-1>",self._open_contact)
        self.contact_link.bind("<Return>",self._open_contact)
        self.contact_link.bind("<space>",self._open_contact)
        self.progress=ttk.Progressbar(header,mode="indeterminate",length=120)
        self.progress.pack(side="right")
        footer=ttk.Frame(self.root,padding=(16,5));footer.pack(side="bottom",fill="x")
        ttk.Label(footer,textvariable=self.status,wraplength=1000).pack(side="left")
        self.required_banner=tk.Frame(self.root,bg="#fff1d6",padx=10,pady=7)
        tk.Label(self.required_banner,textvariable=self.required_text,bg="#fff1d6",fg="#784800",wraplength=700,anchor="w",justify="left").pack(side="left",fill="x",expand=True)
        ttk.Button(self.required_banner,text="Install required update",command=self._required_install).pack(side="right")
        outer=ttk.Frame(self.root,padding=(14,2,14,4));outer.pack(fill="both",expand=True)
        self.outer=outer
        left=ttk.Frame(outer,width=410);left.pack(side="left",fill="y",padx=(0,12))
        # Compact scrolling control pane for small laptop screens.
        scroll=tk.Canvas(left,bg=BG,width=390,highlightthickness=0)
        sb=ttk.Scrollbar(left,orient="vertical",command=scroll.yview)
        scroll.configure(yscrollcommand=sb.set)
        scroll.pack(side="left",fill="both",expand=True);sb.pack(side="right",fill="y")
        controls=ttk.Frame(scroll); win=scroll.create_window((0,0),window=controls,anchor="nw")
        controls.bind("<Configure>",lambda e: scroll.configure(scrollregion=scroll.bbox("all")))
        scroll.bind("<Configure>",lambda e: scroll.itemconfigure(win,width=e.width))

        panel=self._panel(controls,"Scanner")
        self.device_box=ttk.Combobox(panel,textvariable=self.device,state="readonly",width=34)
        self.device_box.pack(fill="x",pady=(0,5))
        row=ttk.Frame(panel,style="Panel.TFrame");row.pack(fill="x")
        ttk.Button(row,text="Discover scanners",command=self.refresh).pack(side="left")
        ttk.Label(row,text="DPI",style="Panel.TLabel").pack(side="left",padx=(8,4))
        ttk.Combobox(row,textvariable=self.dpi,values=("150","200","300","400","600"),state="readonly",width=5).pack(side="left")
        row=ttk.Frame(panel,style="Panel.TFrame");row.pack(fill="x",pady=(5,0))
        ttk.Entry(row,textvariable=self.address,width=19).pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="Check local IP",command=self.check_ip).pack(side="left",padx=(5,0))
        self._label(panel,text="WIA or eSCL network discovery. For other drivers, try the optional bridge.").pack(anchor="w",pady=(4,0))
        bridge=ttk.Frame(panel,style="Panel.TFrame");bridge.pack(fill="x",pady=(8,0))
        ttk.Button(bridge,text="Find more (NAPS2)",command=self.discover_bridge).pack(side="left")
        ttk.Combobox(bridge,textvariable=self.bridge_driver,values=tuple(naps2.DRIVERS),width=8,state="readonly").pack(side="left",padx=(6,0))
        ttk.Label(panel,text="NAPS2 scan area",style="Small.TLabel").pack(anchor="w",pady=(5,0))
        ttk.Combobox(panel,textvariable=self.bridge_area,values=tuple(naps2.AREAS),state="readonly").pack(fill="x")
        self._label(panel,text="Optional NAPS2 install; use Top/Bottom Import if your scanner isn't listed.").pack(anchor="w",pady=(4,0))

        panel=self._panel(controls,"1. Paper")
        pbox=ttk.Combobox(panel,textvariable=self.paper,values=tuple(core.PAPER)+("Custom",),state="readonly")
        pbox.pack(fill="x");pbox.bind("<<ComboboxSelected>>",self._paper_changed)
        row=ttk.Frame(panel,style="Panel.TFrame");row.pack(fill="x",pady=(5,0))
        self._label(row,text="Width (in)").pack(side="left")
        ttk.Entry(row,textvariable=self.width,width=7).pack(side="left",padx=4)
        self._label(row,text="Height (in)").pack(side="left")
        ttk.Entry(row,textvariable=self.height,width=7).pack(side="left",padx=4)

        panel=self._panel(controls,"2. Capture overlapping scans")
        self._label(panel,text="Keep the paper straight and use the same DPI. For pass 2, slide the paper to reveal the bottom; keep ample overlap.").pack(anchor="w",pady=(0,5))
        for kind,v in (("Top",self.top_status),("Bottom",self.bottom_status)):
            row=ttk.Frame(panel,style="Panel.TFrame");row.pack(fill="x",pady=2)
            ttk.Label(row,text=kind,style="Panel.TLabel",width=8).pack(side="left")
            scan_button=ttk.Button(row,text="Scan",command=lambda k=kind:self.capture(k))
            scan_button.pack(side="left");self.capture_buttons.append(scan_button)
            import_button=ttk.Button(row,text="Import",command=lambda k=kind:self.import_image(k))
            import_button.pack(side="left",padx=4);self.capture_buttons.append(import_button)
            ttk.Button(row,text="Rotate 90°",command=lambda k=kind:self.rotate(k)).pack(side="left")
            self._label(panel,var=v).pack(anchor="w",padx=(2,0))

        panel=self._panel(controls,"3. Align and review")
        ttk.Button(panel,text="Auto-align scans",style="Accent.TButton",command=self.auto_align).pack(fill="x")
        self._label(panel,var=self.match_status).pack(anchor="w",pady=(6,4))
        row=ttk.Frame(panel,style="Panel.TFrame");row.pack(fill="x")
        self._label(row,text="X offset (px)").pack(side="left")
        ttk.Spinbox(row,textvariable=self.dx,from_=-2000,to=2000,width=7,increment=1).pack(side="left",padx=4)
        self._label(row,text="Y (px)").pack(side="left")
        ttk.Spinbox(row,textvariable=self.dy,from_=1,to=20000,width=8,increment=1).pack(side="left",padx=4)
        row=ttk.Frame(panel,style="Panel.TFrame");row.pack(fill="x",pady=(6,0))
        ttk.Combobox(row,textvariable=self.mode,values=("Smart document","Clean document","Original","Gentle contrast","Grayscale","Black and white"),state="readonly",width=18).pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="Update preview",command=self.update_preview).pack(side="left",padx=(4,0))
        strength=ttk.Frame(panel,style="Panel.TFrame");strength.pack(fill="x",pady=(6,0))
        self._label(strength,text="Strength (%)").pack(side="left")
        ttk.Scale(strength,from_=0,to=100,variable=self.intensity,orient="horizontal",
                  command=lambda v:self.intensity.set(round(float(v)))).pack(side="left",fill="x",expand=True,padx=5)
        ttk.Label(strength,textvariable=self.intensity,style="Panel.TLabel",width=4).pack(side="right")
        geometry=ttk.Frame(panel,style="Panel.TFrame");geometry.pack(fill="x",pady=(5,0))
        ttk.Checkbutton(geometry,text="Auto crop",variable=self.auto_crop).pack(side="left")
        ttk.Checkbutton(geometry,text="Straighten",variable=self.auto_deskew).pack(side="left",padx=8)
        self._label(panel,text="Geometry tools are optional. Update preview and compare before adding.").pack(anchor="w",pady=(3,0))
        row=ttk.Frame(panel,style="Panel.TFrame");row.pack(fill="x",pady=(6,0))
        ttk.Button(row,text="Add stitched page",style="Accent.TButton",command=self.add_stitched).pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="Add top only",command=self.add_single).pack(side="left",padx=(4,0))
        ttk.Button(panel,text="Clear current scans",command=self.clear_scans).pack(fill="x",pady=(5,0))

        right=ttk.Frame(outer);right.pack(side="left",fill="both",expand=True)
        preview_panel=ttk.Frame(right,style="Panel.TFrame",padding=10);preview_panel.pack(fill="both",expand=True)
        head=ttk.Frame(preview_panel,style="Panel.TFrame");head.pack(fill="x")
        ttk.Label(head,text="Page preview",style="Heading.TLabel").pack(side="left")
        ttk.Label(head,textvariable=self.preview_label,style="Small.TLabel").pack(side="right")
        compare_row=ttk.Frame(preview_panel,style="Panel.TFrame");compare_row.pack(fill="x",pady=(5,0))
        self.compare_button=ttk.Button(compare_row,textvariable=self.compare_label,command=self.toggle_compare,state="disabled")
        self.compare_button.pack(side="left")
        self.compare_hint=tk.StringVar(value="")
        ttk.Label(compare_row,textvariable=self.compare_hint,style="Small.TLabel",wraplength=400).pack(side="left",padx=8)
        self.canvas=tk.Canvas(preview_panel,bg="#dce3eb",highlightthickness=0)
        self.canvas.pack(fill="both",expand=True,pady=(6,0))
        self.canvas.bind("<Configure>",lambda e:self._show_preview())
        # Scrollable full-resolution review opened on double click.
        self.canvas.bind("<Double-Button-1>",lambda e:self.full_preview())

        page_panel=ttk.Frame(right,style="Panel.TFrame",padding=10);page_panel.pack(fill="x",pady=(8,0))
        page_heading=ttk.Frame(page_panel,style="Panel.TFrame");page_heading.pack(fill="x")
        self.page_count=tk.StringVar(value="PDF pages (0)")
        ttk.Label(page_heading,textvariable=self.page_count,style="Heading.TLabel").pack(side="left")
        pdf_import=ttk.Button(page_heading,text="Import PDF",command=self.open_pdf)
        pdf_import.pack(side="right");self.capture_buttons.append(pdf_import)
        queue_frame=ttk.Frame(page_panel,style="Panel.TFrame");queue_frame.pack(fill="x",pady=5)
        self.page_list=tk.Listbox(queue_frame,height=4,selectmode="browse",font=("Segoe UI",10),exportselection=False,bg="white",fg=NAVY,highlightthickness=1,highlightbackground="#cbd5e1")
        page_scroll=ttk.Scrollbar(queue_frame,orient="vertical",command=self.page_list.yview)
        self.page_list.configure(yscrollcommand=page_scroll.set)
        page_scroll.pack(side="right",fill="y")
        self.page_list.pack(side="left",fill="x",expand=True)
        self.page_list.bind("<<ListboxSelect>>",self.select_page)
        quality_row=ttk.Frame(page_panel,style="Panel.TFrame");quality_row.pack(fill="x",pady=(0,6))
        ttk.Label(quality_row,text="PDF quality",style="Small.TLabel").pack(side="left")
        self.export_quality_box=ttk.Combobox(quality_row,textvariable=self.export_preset,
            values=tuple(core.EXPORT_PRESETS),state="readonly",width=29)
        self.export_quality_box.pack(side="left",padx=6)
        ttk.Label(quality_row,text="New scans only",style="Small.TLabel").pack(side="left")
        row=ttk.Frame(page_panel,style="Panel.TFrame");row.pack(fill="x")
        ttk.Button(row,text="Move up",command=lambda:self.move_page(-1)).pack(side="left")
        ttk.Button(row,text="Move down",command=lambda:self.move_page(1)).pack(side="left",padx=4)
        ttk.Button(row,text="Remove",command=self.remove_page).pack(side="left")
        ttk.Button(row,text="Export PDF",style="Accent.TButton",command=self.export).pack(side="right")
        ttk.Button(row,text="Preview at full size",command=self.full_preview).pack(side="right",padx=5)
        self._show_preview()

    def _paper_changed(self,event=None):
        if self.paper.get() in core.PAPER:
            w,h=core.PAPER[self.paper.get()]
            self.width.set(f"{w:.4g}");self.height.set(f"{h:.4g}")
        self.render_token=None

    def _paper_size(self):
        try: w,h=float(self.width.get()),float(self.height.get())
        except ValueError: raise ValueError("Enter valid paper dimensions in inches.")
        if not (3<=w<=17 and 3<=h<=30):
            raise ValueError("Paper dimensions must be within 3–17 inches wide and 3–30 inches high.")
        return w,h

    def _run(self,label,task,done):
        if self.busy:
            self.status.set("Please wait for the current operation.")
            return
        self.busy=True;self.status.set(label);self.progress.start(12)
        def worker():
            try: self.q.put((done,task(),None))
            except Exception as exc: self.q.put((done,None,str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def _poll(self):
        try:
            while True:
                done,result,error=self.q.get_nowait()
                self.busy=False;self.progress.stop()
                if error:
                    was_installing=getattr(self,"update_installing",False)
                    self.update_installing=False
                    if was_installing:
                        self._set_required_update(None)
                    popup=getattr(self,"update_popup",None)
                    if popup is not None and popup.winfo_exists():popup.destroy()
                    self.status.set("Operation failed. "+error)
                    messagebox.showerror("LongScan",error,parent=self.root)
                else:
                    try: done(result)
                    except Exception as exc:
                        self.status.set(str(exc)); messagebox.showerror("LongScan",str(exc),parent=self.root)
        except queue.Empty: pass
        self.root.after(100,self._poll)

    def refresh(self):
        def task():
            result=[];notes=[]
            try:result.extend(scanners.discover_wia())
            except Exception as e:notes.append("WIA: "+str(e))
            try:result.extend(scanners.discover_escl())
            except Exception as e:notes.append("Network: "+str(e))
            return result,notes
        def done(result):
            devices,notes=result
            existing=[d for d in self.devices if d.provider.startswith("NAPS2 ")]
            self.devices=devices+existing
            self._update_devices()
            self.status.set(f"Found {len(devices)} scanner(s). "+(" ".join(notes) if notes else "Install the vendor scanner driver if your device is missing."))
        self._run("Searching installed drivers and local AirScan advertisements…",task,done)

    def discover_bridge(self):
        if self.busy:return
        if not self.bridge_console:
            self.bridge_console=naps2.find_console()
        if not self.bridge_console:
            if not messagebox.askokcancel("Optional scanner bridge",
                "Install NAPS2 from https://www.naps2.com/ and your scanner's driver. "
                "If NAPS2 is already installed, click OK to locate NAPS2.Console.exe. "
                "Cancel to use built-in discovery or import saved scans."):
                return
            p=filedialog.askopenfilename(title="Locate installed NAPS2.Console.exe",filetypes=[("NAPS2 console","NAPS2.Console.exe"),("Executables","*.exe")])
            if not p:return
            try:self.bridge_console=naps2.validate_console(p)
            except Exception as exc:messagebox.showerror("Scanner bridge",str(exc));return
        console,driver=self.bridge_console,self.bridge_driver.get()
        def done(devices):
            provider=f"NAPS2 {driver} (beta)"
            self.devices=[d for d in self.devices if d.provider!=provider]+devices
            self._update_devices()
            if devices:
                self.device_box.current(self.devices.index(devices[0]))
                self.status.set(f"Found {len(devices)} NAPS2 {driver} device(s). Check flatbed scan area and DPI.")
            else:
                self.status.set(f"No NAPS2 {driver} scanners found. Try another driver or import scans.")
        self._run(f"Searching NAPS2 {driver} drivers…",lambda:naps2.discover(console,driver),done)

    def _update_devices(self):
        labels=[str(d) for d in self.devices]
        self.device_box.configure(values=labels)
        if labels:self.device_box.current(0)
        else:self.device.set("")

    def check_ip(self):
        value=self.address.get().strip()
        if not value:
            messagebox.showinfo("Scanner IP","Enter the printer's local IP address first.");return
        def done(device):
            if device.identifier not in [d.identifier for d in self.devices]:
                self.devices.append(device)
            self._update_devices()
            self.device_box.current(next(i for i,d in enumerate(self.devices) if d.identifier==device.identifier))
            self.status.set(f"Found eSCL flatbed: {device.name}. Hardware scanning remains experimental.")
        self._run("Checking scanner capabilities…",lambda:scanners.check_escl(value),done)

    def capture(self,kind):
        if self.busy or not self._new_input_allowed():return
        idx=self.device_box.current()
        if idx<0:
            messagebox.showinfo("Select scanner","Discover and select a scanner, or import scanned images.");return
        if not messagebox.askokcancel("Ready to scan",f"Place the {kind.lower()} portion of the document on the flatbed, close the lid gently, and press OK."):
            return
        if not self._new_input_allowed():return
        dev=self.devices[idx];dpi=int(self.dpi.get())
        if dev.provider.startswith("NAPS2 "):
            console,area=self.bridge_console,self.bridge_area.get()
            task=lambda:naps2.scan(console,dev,dpi,area)
        else:
            task=lambda:scanners.scan(dev,dpi)
        self._run(f"Scanning {kind.lower()} portion at requested {dpi} DPI…",task,lambda im:self._set_scan(kind,im))

    def import_image(self,kind):
        if self.busy or not self._new_input_allowed():return
        path=filedialog.askopenfilename(title=f"Import {kind.lower()} scan",filetypes=[("Scans","*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.pdf"),("Images","*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp"),("Single-page PDF","*.pdf"),("All files","*.*")])
        if path and self._new_input_allowed():
            dpi=int(self.dpi.get())
            self._run("Loading scan…",lambda:core.load_capture(path,dpi),lambda im:self._set_scan(kind,im))

    def _set_scan(self,kind,image):
        if kind=="Top":
            self.top=image;self.top_status.set(f"Loaded · {image.width} × {image.height} px")
        else:
            self.bottom=image;self.bottom_status.set(f"Loaded · {image.width} × {image.height} px")
        self.alignment=None;self.render_token=None;self.current=None
        self._reset_compare()
        self.preview_image=image;self.preview_label.set(f"{kind} scan · {image.width} × {image.height} px")
        self._show_preview()
        self.match_status.set("Both scans loaded. Click Auto-align." if self.top is not None and self.bottom is not None else "Load the other portion, with overlapping content.")
        self.status.set(f"{kind} scan loaded. Inspect it before continuing.")

    def rotate(self,kind):
        if self.busy:return
        image=self.top if kind=="Top" else self.bottom
        if image is not None:self._set_scan(kind,image.transpose(Image.Transpose.ROTATE_270))

    def auto_align(self):
        if self.busy:return
        if self.top is None or self.bottom is None:
            messagebox.showinfo("Two scans needed","Load both overlapping scans first.");return
        try:paper=self._paper_size()
        except Exception as e: messagebox.showerror("Paper size",str(e));return
        top,bottom=self.top,self.bottom
        def done(alignment):
            self.alignment=alignment
            self.dx.set(str(alignment.dx));self.dy.set(str(alignment.dy))
            self.match_status.set(f"{alignment.message} (match score {alignment.confidence:.2f})")
            self.update_preview()
        self._run("Analyzing the common image area and matching text…",lambda:core.estimate_alignment(top,bottom,paper),done)

    def _token(self,single=False):
        options=enhancement.ReviewOptions(self.mode.get(),self.intensity.get(),self.auto_crop.get(),self.auto_deskew.get())
        return (id(self.top),None if single else id(self.bottom),
                0 if single else int(self.dx.get()),0 if single else int(self.dy.get()),
                options,self._paper_size())

    def _reset_compare(self):
        self.preview_original=None
        self.before_visible=False
        self.compare_label.set("Show original")
        self.compare_hint.set("")
        self.compare_button.configure(state="disabled")

    def toggle_compare(self):
        if self.busy or self.preview_original is None or self.preview_image is not self.current:return
        self.before_visible=not self.before_visible
        self.compare_label.set("Show enhanced" if self.before_visible else "Show original")
        self.compare_hint.set("BEFORE · original capture" if self.before_visible else "AFTER · enhanced preview")
        self._show_preview()

    def _display_image(self):
        if self.before_visible and self.preview_image is self.current and self.preview_original is not None:
            return self.preview_original
        return self.preview_image

    def update_preview(self,single=False):
        if self.busy:return
        if self.top is None:
            messagebox.showinfo("Scan needed","Load a top scan first.");return
        single=single or self.bottom is None
        try: token=self._token(single)
        except Exception as e: messagebox.showerror("Invalid offsets or page size",str(e));return
        top,bottom=self.top,self.bottom
        def task():
            raw=top.copy() if single else core.stitch(top,bottom,token[2],token[3])
            result=enhancement.review(raw,token[4])
            return raw,result
        def done(value):
            raw,result=value;image=result.image
            self.current=image;self.render_token=token;self.preview_image=image
            self.preview_original=raw;self.before_visible=False
            self.compare_label.set("Show original")
            self.compare_hint.set("AFTER · enhanced preview")
            self.compare_button.configure(state="normal")
            self.preview_label.set(f"{'Single scan' if single else 'Stitched'} · {image.width} × {image.height} px")
            self.page_list.selection_clear(0,"end")
            self._show_preview()
            length=raw.height/raw.width*token[5][0]
            note=" ".join(result.notes)
            if not single and abs(length-token[5][1])>0.6:
                self.status.set(f"Check alignment: original content length {length:.2f} in vs target {token[5][1]:.2f} in. "+note)
            else:
                self.status.set((note+" " if note else "")+"Inspect all text, signatures, margins and the seam. Compare before/after or double-click for full size.")
        self._run("Preparing document enhancement preview…",task,done)

    def _review_current(self,single):
        try:
            valid=self.current is not None and self.preview_image is self.current and self.render_token==self._token(single)
        except Exception as e:
            messagebox.showerror("LongScan",str(e));return False
        if not valid:
            if single:self.update_preview(single=True)
            else:messagebox.showinfo("Preview required","Auto-align or Update preview first, then inspect the seam.")
            return False
        if self.before_visible:
            self.toggle_compare()
            messagebox.showinfo("Review enhanced page","The enhanced view is now shown. Check it before adding.")
            return False
        return True

    def _queue_reviewed(self):
        self.pages.append((self.current.copy(),self.render_token[5]))
        self._refresh_pages(len(self.pages)-1)
        self.clear_scans();self.select_page()
        self.status.set(f"Page {len(self.pages)} added. Load the next document or export PDF.")

    def add_stitched(self):
        if self.busy:return
        if self.top is None or self.bottom is None:
            messagebox.showinfo("Two scans needed","Load both scans, or use Add top only for a complete single scan.");return
        if not self._review_current(False):return
        warning = "The automatic match is uncertain or was manually entered. " if self.alignment is None or not self.alignment.reliable else ""
        if messagebox.askyesno("Review page",warning+"Have you checked the enhanced preview, including the join, for duplicated or missing text, signatures and margins?"):
            self._queue_reviewed()

    def add_single(self):
        if self.busy:return
        if self.top is None:messagebox.showinfo("No scan","Import or scan a whole page into Top.");return
        if not self._review_current(True):
            return
        if messagebox.askyesno("Review single scan","Have you checked that the enhanced top scan contains the entire document, including all text and margins?"):
            self._queue_reviewed()

    def clear_scans(self):
        if self.busy:return
        self.top=self.bottom=self.current=self.preview_image=None
        self._reset_compare()
        self.alignment=self.render_token=None
        self.top_status.set("Not loaded");self.bottom_status.set("Not loaded")
        self.dx.set("0");self.dy.set("0")
        self.match_status.set("Load the top and bottom scans.")
        self.preview_label.set("No page loaded");self._show_preview()

    def _show_preview(self):
        c=self.canvas;c.delete("all");w=max(10,c.winfo_width());h=max(10,c.winfo_height())
        display=self._display_image()
        if display is None:
            c.create_text(w//2,h//2,text="Your scan preview will appear here",fill=MUTED,font=("Segoe UI",12));return
        thumb=display.copy();thumb.thumbnail((max(1,w-12),max(1,h-12)),Image.Resampling.LANCZOS)
        self.preview_photo=ImageTk.PhotoImage(thumb)
        c.create_image(w//2,h//2,image=self.preview_photo)

    def full_preview(self):
        display=self._display_image()
        if display is None:return
        win=tk.Toplevel(self.root);win.title("Full-resolution page review · "+("Original" if self.before_visible else "Current"));win.geometry("950x700")
        frame=ttk.Frame(win);frame.pack(fill="both",expand=True)
        ca=tk.Canvas(frame,bg="#cbd5e1");xs=ttk.Scrollbar(frame,orient="horizontal",command=ca.xview);ys=ttk.Scrollbar(frame,orient="vertical",command=ca.yview)
        ca.configure(xscrollcommand=xs.set,yscrollcommand=ys.set)
        ys.pack(side="right",fill="y");xs.pack(side="bottom",fill="x");ca.pack(fill="both",expand=True)
        ca.photo=ImageTk.PhotoImage(display)
        ca.create_image(0,0,image=ca.photo,anchor="nw")
        ca.configure(scrollregion=(0,0,display.width,display.height))
        ca.bind("<ButtonPress-1>",lambda e:ca.scan_mark(e.x,e.y))
        ca.bind("<B1-Motion>",lambda e:ca.scan_dragto(e.x,e.y,gain=1))

    def open_pdf(self):
        if self.busy or not self._new_input_allowed():return
        path=filedialog.askopenfilename(title="Import existing PDF",filetypes=[("PDF document","*.pdf")])
        if not path or not self._new_input_allowed():return
        def done(pages):
            start=len(self.pages)
            self.pages.extend(pages)
            self._refresh_pages(start)
            self.select_page()
            self.status.set(f"Imported {len(pages)} PDF page(s). Scan more pages or export a new PDF.")
        self._run("Reading existing PDF pages locally…",lambda:core.import_pdf(path),done)

    def _refresh_pages(self,selection=None):
        self.page_count.set(f"PDF pages ({len(self.pages)})")
        self.page_list.delete(0,"end")
        for i,(im,paper) in enumerate(self.pages,1):
            detail=f"Imported PDF · source page {im.index+1}" if isinstance(im,core.ImportedPDFPage) else f"{im.width} × {im.height} px"
            self.page_list.insert("end",f"Page {i}   ·   {paper[0]:.3g} × {paper[1]:.3g} in   ·   {detail}")
        if selection is not None and 0<=selection<len(self.pages):
            self.page_list.selection_set(selection);self.page_list.see(selection)

    def _selected(self):
        s=self.page_list.curselection();return int(s[0]) if s else None
    def select_page(self,event=None):
        # PDFium calls must not run concurrently with the PDF-import worker.
        if self.busy:return
        i=self._selected()
        if i is not None:
            item=self.pages[i][0]
            self._reset_compare()
            try:
                image=item.preview() if isinstance(item,core.ImportedPDFPage) else item
            except Exception as exc:
                self.preview_image=None;self.preview_label.set("Preview unavailable");self._show_preview()
                messagebox.showerror("PDF preview",str(exc));return
            self.preview_image=image
            self.preview_label.set(f"{'Imported' if isinstance(item,core.ImportedPDFPage) else 'Saved'} page {i+1}")
            self._show_preview()
    def move_page(self,direction):
        if self.busy:return
        i=self._selected()
        if i is not None and 0<=i+direction<len(self.pages):
            self.pages[i],self.pages[i+direction]=self.pages[i+direction],self.pages[i];self._refresh_pages(i+direction);self.select_page()
    def remove_page(self):
        if self.busy:return
        i=self._selected()
        if i is not None and messagebox.askyesno("Remove page",f"Remove page {i+1} from the PDF queue?"):
            del self.pages[i];self._refresh_pages();self._reset_compare();self.preview_image=None;self.preview_label.set("No page selected");self._show_preview()
    def export(self):
        if self.busy:return
        if not self.pages:
            messagebox.showinfo("No pages","Add at least one reviewed page before exporting.");return
        dest=filedialog.asksaveasfilename(title="Export scanned PDF",defaultextension=".pdf",initialfile="LongScan.pdf",filetypes=[("PDF document","*.pdf")])
        if not dest:return
        pages=list(self.pages)
        preset=self.export_preset.get()
        def done(path):
            size=path.stat().st_size/1024
            detail=f"{size/1024:.2f} MB" if size>=1024 else f"{size:.0f} KB"
            self.status.set(f"Saved {path.name} ({len(pages)} pages, {detail}).")
            messagebox.showinfo("PDF exported",f"Saved {len(pages)} pages ({detail}) to:\n{path}")
        self._run("Creating PDF locally…",lambda:core.export_pdf(pages,dest,preset=preset),done)

def main():
    root=tk.Tk()
    LongScanApp(root)
    root.mainloop()

if __name__=="__main__":
    main()
