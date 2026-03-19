import tkinter as tk
from tkinter import ttk
from core.excel_watcher import ExcelWatcher
from ui.dynamic_table import DynamicTable


class MainWindow:

    def __init__(self, root, data_service):

        self.root = root
        self.service = data_service

        self.root.title("Project Management Application")
        self.root.geometry("1000x600")

        self.table_frame = None
        self.current_table = None
        self.current_sheet = None
        self.watcher = None

        self.build_layout()
        self.start_watcher()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def build_layout(self):

        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill="both", expand=True)

        # Left navigation
        nav_frame = ttk.Frame(main_frame, width=200)
        nav_frame.pack(side="left", fill="y")

        # Right content
        self.table_frame = ttk.Frame(main_frame)
        self.table_frame.pack(side="right", fill="both", expand=True)

        self.build_sheet_list(nav_frame)

    def build_sheet_list(self, parent):

        ttk.Label(parent, text="Sheets").pack(pady=10)

        sheets = self.service.get_sheets()

        for sheet in sheets:

            btn = ttk.Button(
                parent,
                text=sheet,
                command=lambda s=sheet: self.load_sheet(s)
            )

            btn.pack(fill="x", padx=10, pady=5)

    def load_sheet(self, sheet_name):

        self.current_sheet = sheet_name

        # clear existing table
        for widget in self.table_frame.winfo_children():
            widget.destroy()

        self.current_table = DynamicTable(
            self.table_frame,
            self.service,
            sheet_name
        )

        self.current_table.pack(fill="both", expand=True)

    def start_watcher(self):

        self.watcher = ExcelWatcher(self.on_excel_changed)
        self.watcher.start()

    def on_excel_changed(self):

        # Schedule refresh on main Tkinter thread (safe from background thread)
        self.root.after(0, self.refresh_current_table)

    def refresh_current_table(self):

        if self.current_table and self.current_sheet:
            self.current_table.refresh()

    def on_close(self):

        if self.watcher:
            self.watcher.stop()

        self.root.destroy()