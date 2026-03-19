from repository.excel_repository import ExcelRepository
from core.schema_reader import SchemaReader
import pandas as pd
from datetime import datetime

from services.progress_service import ProgressService
from services.project_status_service import ProjectStatusService


class DataService:

    def __init__(self):

        self.repo = ExcelRepository()
        self.schema_reader = SchemaReader()

    # ==============================
    # BASIC METHODS
    # ==============================
    def get_sheets(self):
        return self.repo.get_all_sheets()

    def get_schema(self):
        return self.schema_reader.get_schema()

    def get_sheet_data(self, sheet_name):
        return self.repo.read_sheet(sheet_name)

    def get_columns(self, sheet_name):
        return self.repo.get_columns(sheet_name)

    def add_row(self, sheet_name, row_data):
        self.repo.append_row(sheet_name, row_data)

    def update_row(self, sheet_name, row_index, updated_data):
        self.repo.update_row(sheet_name, row_index, updated_data)

    def update_row_by_id(self, sheet_name, key_column, key_value, updated_data):
        self.repo.update_row_by_id(sheet_name, key_column, key_value, updated_data)

    def delete_row(self, sheet_name, row_index):
        self.repo.delete_row(sheet_name, row_index)

    # ==============================
    # 🔍 DYNAMIC SHEET DETECTION
    # ==============================
    def get_task_sheet(self):

        for sheet in self.get_sheets():

            cols = self.get_columns(sheet)

            if "TaskID" in cols and "ProjectID" in cols:
                return sheet

        return None

    def get_project_status_sheet(self):

        for sheet in self.get_sheets():

            cols = self.get_columns(sheet)

            if "ProjectID" in cols and "Progress" in cols:
                return sheet

        return None

    # ==============================
    # TASK ID GENERATION
    # ==============================
    def generate_task_id(self):

        task_sheet = self.get_task_sheet()

        df = self.repo.read_sheet(task_sheet)

        if df.empty or "TaskID" not in df.columns:
            return 1

        # 🔥 SAFE conversion
        task_ids = pd.to_numeric(df["TaskID"], errors="coerce")

        task_ids = task_ids.dropna()

        if task_ids.empty:
            return 1

        return int(task_ids.max()) + 1

    # ==============================
    # 🚀 MAIN ENGINE (DYNAMIC)
    # ==============================
    def update_project_metrics(self, project_id):

        task_sheet = self.get_task_sheet()
        status_sheet = self.get_project_status_sheet()

        if not task_sheet:
            print("❌ Task sheet not found")
            return

        if not status_sheet:
            print("❌ ProjectStatus sheet not found")
            return

        tasks_df = self.get_sheet_data(task_sheet)

        # 🔍 Detect column names dynamically
        cols = tasks_df.columns.tolist()

        project_col = "ProjectID"
        progress_col = "Progress"
        end_date_col = "EndDate"

        # Filter project tasks
        tasks = [
            t for t in tasks_df.to_dict("records")
            if str(t.get(project_col)) == str(project_id)
        ]

        if not tasks:
            return

        progress_service = ProgressService()
        status_service = ProjectStatusService()

        # 1️⃣ Calculate task + hierarchy progress
        tasks = progress_service.calculate_task_progress(tasks)

        # 2️⃣ Project progress
        project_progress = progress_service.calculate_project_progress(tasks)

        # 3️⃣ Status
        status = status_service.calculate_status(tasks)

        # ==============================
        # UPDATE PROJECT STATUS SHEET
        # ==============================
        status_df = self.get_sheet_data(status_sheet)

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        new_row = {
            "ProjectID": project_id,
            "Progress": project_progress,
            "AutoStatus": status,
            "LastUpdated": now
        }

        # If columns missing → create dynamically
        for col in new_row.keys():
            if col not in status_df.columns:
                status_df[col] = ""

        existing = status_df[
            status_df["ProjectID"].astype(str) == str(project_id)
        ]

        if not existing.empty:

            idx = existing.index[0]

            for key, value in new_row.items():

                if key not in status_df.columns:
                    status_df[key] = ""

                # 🔥 Fix dtype issues
                if key == "ProjectID":
                    value = str(value)

                if key == "Progress":
                    value = float(value) if value not in ["", None] else 0.0

                status_df.loc[idx, key] = value

        else:
            status_df = pd.concat(
                [status_df, pd.DataFrame([new_row])],
                ignore_index=True
            )

        # Save
        self.repo.write_sheet(status_sheet, status_df)

        print(f"✅ Project {project_id} → {project_progress}% | {status}")