from config.settings import Settings
from repository.excel_repository import ExcelRepository
from core.schema_reader import SchemaReader
from services.data_service import DataService
from ui.dynamic_table import DynamicTable
import tkinter as tk
from ui.main_window import MainWindow
from tkinter import ttk


def main():
    """
    Application starting point
    """

    print("Starting Project Management Application")

    print("Excel file location:")
    print(Settings.EXCEL_FILE)

    if not Settings.EXCEL_FILE.exists():
        print("Excel file not found.")
        return

    print("Excel file found successfully.")

    service = DataService()

    root = tk.Tk()

    style = ttk.Style()

    # Use better theme
    style.theme_use("clam")

    # Global styles
    style.configure("TFrame", background="#f4f6f9")
    style.configure("TLabel", background="#f4f6f9", font=("Segoe UI", 10))
    style.configure("TButton", font=("Segoe UI", 10), padding=6)

    style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
    style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

    style.map(
        "Treeview",
        background=[("selected", "#4a90e2")],
        foreground=[("selected", "white")]
    )

    app = MainWindow(root, service)

    root.mainloop()
    


if __name__ == "__main__":
    main()