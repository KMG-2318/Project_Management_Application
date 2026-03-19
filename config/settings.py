from pathlib import Path


class Settings:
    """
    Application configuration settings
    """

    # Root directory of project
    BASE_DIR = Path(__file__).resolve().parent.parent

    # Input folder
    INPUT_FOLDER = BASE_DIR / "input"

    # Excel file location
    EXCEL_FILE = INPUT_FOLDER / "project_data.xlsx"

    # Log folder
    LOG_FOLDER = BASE_DIR / "logs"

    # Sheet names
    SHEETS = {
        "projects": "Projects",
        "tasks": "Tasks",
        "status": "ProjectStatus"
    }