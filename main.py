from config.settings import Settings
from repository.excel_repository import ExcelRepository
from core.schema_reader import SchemaReader
from services.data_service import DataService
from ui.dynamic_table import DynamicTable
import tkinter as tk
from ui.main_window import MainWindow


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

    app = MainWindow(root, service)

    root.mainloop()
    


if __name__ == "__main__":
    main()