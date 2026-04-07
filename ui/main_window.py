import tkinter as tk
from tkinter import ttk
from core.excel_watcher import ExcelWatcher
from ui.dynamic_table import DynamicTable
from ui.timeline_view import TimelineView


class MainWindow:

    def __init__(self, root, data_service):

        self.root    = root
        self.service = data_service

        self.root.title("Project Management Application")
        self.root.geometry("1200x700")
        self.root.minsize(900, 600)

        self.current_table  = None
        self.current_sheet  = None
        self.watcher        = None
        self.timeline       = None
        self._timeline_open = False

        self._build_layout()
        self.start_watcher()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Auto-redirect to first sheet (Projects) on startup
        self.root.after(100, self._load_default_sheet)

    def _load_default_sheet(self):
        sheets = self.service.get_sheets()
        if sheets:
            self.load_sheet(sheets[0])

    # =========================================================================
    # LAYOUT
    # =========================================================================
    def _build_layout(self):

        self.root.configure(bg="#0F1117")

        # sidebar
        self.sidebar = tk.Frame(self.root, bg="#161B27", width=130)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        tk.Label(
            self.sidebar,
            text="SHEETS",
            fg="#475569", bg="#161B27",
            font=("Consolas", 8, "bold"),
            pady=16
        ).pack(fill="x", padx=12)

        tk.Frame(self.sidebar, bg="#252D3D", height=1).pack(fill="x")

        # main area
        self.main_area = tk.Frame(self.root, bg="#0F1117")
        self.main_area.pack(side="left", fill="both", expand=True)

        # title bar
        self.title_bar = tk.Frame(self.main_area, bg="#1C2333", height=48)
        self.title_bar.pack(fill="x")
        self.title_bar.pack_propagate(False)

        self.title_label = tk.Label(
            self.title_bar,
            text="",
            fg="#E2E8F0", bg="#1C2333",
            font=("Consolas", 13, "bold"),
            padx=16
        )
        self.title_label.pack(side="left", fill="y")

        # timeline toggle button
        self.timeline_btn = tk.Label(
            self.title_bar,
            text="📅  Timeline",
            fg="#64748B", bg="#1C2333",
            font=("Consolas", 9),
            padx=14, cursor="hand2"
        )
        self.timeline_btn.bind("<Button-1>", lambda e: self._toggle_timeline())
        self.timeline_btn.bind("<Enter>",
            lambda e: self.timeline_btn.configure(fg="#3B82F6", bg="#1A2845"))
        self.timeline_btn.bind("<Leave>",
            lambda e: self.timeline_btn.configure(
                fg="#3B82F6" if self._timeline_open else "#64748B",
                bg="#1A2845" if self._timeline_open else "#1C2333"
            ))

        # content frame — table lives here
        self.content_frame = tk.Frame(self.main_area, bg="#0F1117")
        self.content_frame.pack(fill="both", expand=True)

        # timeline overlay frame — placed on top via place() when open
        self.timeline_overlay = tk.Frame(self.main_area, bg="#0F1117")

        self._build_sidebar_buttons()

    def _build_sidebar_buttons(self):
        sheets = self.service.get_sheets()
        self._sidebar_btns = {}

        for sheet in sheets:
            btn = tk.Label(
                self.sidebar,
                text=sheet,
                fg="#94A3B8", bg="#161B27",
                font=("Consolas", 10),
                pady=11, padx=14,
                anchor="w", cursor="hand2"
            )
            btn.pack(fill="x")
            btn.bind("<Button-1>",  lambda e, s=sheet: self.load_sheet(s))
            btn.bind("<Enter>",     lambda e, b=btn: b.configure(
                bg="#1E2A3A", fg="#FFFFFF"))
            btn.bind("<Leave>",     lambda e, b=btn, s=sheet: b.configure(
                bg="#1A2845" if s == self.current_sheet else "#161B27",
                fg="#FFFFFF"  if s == self.current_sheet else "#94A3B8"
            ))
            self._sidebar_btns[sheet] = btn

    # =========================================================================
    # LOAD SHEET
    # =========================================================================
    def load_sheet(self, sheet_name):

        self._close_timeline_panel()

        self.current_sheet  = sheet_name
        self._timeline_open = False

        # highlight active sidebar button
        for s, b in self._sidebar_btns.items():
            b.configure(
                bg="#1A2845" if s == sheet_name else "#161B27",
                fg="#FFFFFF"  if s == sheet_name else "#94A3B8"
            )

        self.title_label.configure(text=sheet_name.upper())

        # show/hide timeline button
        if sheet_name == "Tasks":
            self.timeline_btn.pack(side="right", fill="y", padx=4)
            self.timeline_btn.configure(
                text="📅  Timeline", fg="#64748B", bg="#1C2333")
        else:
            self.timeline_btn.pack_forget()

        # clear old content
        for w in self.content_frame.winfo_children():
            w.destroy()
        self.current_table = None
        self.timeline      = None

        # build table
        self.current_table = DynamicTable(
            self.content_frame, self.service, sheet_name)
        self.current_table.pack(fill="both", expand=True)

    # =========================================================================
    # TIMELINE TOGGLE
    # =========================================================================
    def _toggle_timeline(self):
        if self._timeline_open:
            self._close_timeline_panel()
        else:
            self._open_timeline_panel()

    def _open_timeline_panel(self):
        if self.current_sheet != "Tasks":
            return

        self._timeline_open = True
        self.timeline_btn.configure(
            text="✕  Close Timeline", fg="#3B82F6", bg="#1A2845")

        # destroy old timeline widgets if any
        for w in self.timeline_overlay.winfo_children():
            w.destroy()

        # build timeline inside overlay
        self.timeline = TimelineView(
            self.timeline_overlay, self.service, "Tasks")
        self.timeline.pack(fill="both", expand=True)

        # wire drag-drop callback
        self.timeline.on_data_changed = self._on_timeline_data_changed

        # cover the content frame completely (below title bar)
        self.root.update_idletasks()
        self.timeline_overlay.place(
            in_=self.content_frame,
            x=0, y=0,
            relwidth=1.0, relheight=1.0
        )
        self.timeline_overlay.lift()

    def _close_timeline_panel(self):
        self._timeline_open = False
        self.timeline_overlay.place_forget()
        self.timeline = None

        if hasattr(self, "timeline_btn"):
            self.timeline_btn.configure(
                text="📅  Timeline", fg="#64748B", bg="#1C2333")

    # =========================================================================
    # DRAG-DROP CALLBACK
    # =========================================================================
    def _on_timeline_data_changed(self):
        """
        Called by TimelineView._save_task_dates() after a successful drag-drop.
        Refreshes the task table so new dates appear immediately.
        """
        print("🔄 Timeline drag complete — refreshing task table...")
        if self.current_table:
            self.current_table.refresh()

    # =========================================================================
    # EXCEL WATCHER
    # =========================================================================
    def start_watcher(self):
        self.watcher = ExcelWatcher(self.on_excel_changed)
        self.watcher.start()

    def on_excel_changed(self):
        self.root.after(0, self._refresh_all)

    def _refresh_all(self):
        if self.current_table:
            self.current_table.refresh()
        if self.timeline:
            self.timeline.load_data()

    # =========================================================================
    # CLEAN EXIT
    # =========================================================================
    def on_close(self):
        if self.watcher:
            self.watcher.stop()
        self.root.destroy()