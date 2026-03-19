import tkinter as tk
from tkinter import ttk
import math

from ui.toolbar import CommandToolbar
from ui.dynamic_form import DynamicForm
from core.task_hierarchy import TaskHierarchyBuilder
from core.hierarchy_validator import HierarchyValidator


class DynamicTable(ttk.Frame):

    def __init__(self, parent, data_service, sheet_name):

        super().__init__(parent)

        self.data_service = data_service
        self.sheet_name = sheet_name

        self.tree = None

        self.build_table()

    # ==============================
    # CLEAN DATA (FIXED)
    # ==============================
    def clean_data(self, data):

        for k, v in data.items():

            if v is None:
                continue

            # ✅ Handle real NaN
            if isinstance(v, float) and math.isnan(v):
                data[k] = None
                continue

            if str(v).strip().lower() in ["", "nan", "none"]:
                data[k] = None

        # Safe Progress handling
        if "Progress" in data:
            try:
                data["Progress"] = float(data["Progress"])
            except:
                data["Progress"] = 0.0

        return data

    # ==============================
    # UI BUILD
    # ==============================
    def build_table(self):

        toolbar = CommandToolbar(
            self,
            self.add_record,
            self.add_subtask,
            self.edit_record,
            self.delete_record,
            self.refresh
        )

        toolbar.pack(fill="x")

        columns = self.data_service.get_columns(self.sheet_name)

        self.tree = ttk.Treeview(
            self,
            columns=columns,
            show="tree headings"
        )

        self.tree.heading("#0", text="Task Hierarchy")
        self.tree.column("#0", width=250)

        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=120)

        self.tree.pack(fill="both", expand=True)

        self.load_data()

    # ==============================
    # LOAD DATA
    # ==============================
    def load_data(self):

        df = self.data_service.get_sheet_data(self.sheet_name)

        if self.sheet_name.lower() != "tasks":

            for row in df.itertuples(index=False):
                self.tree.insert("", "end", values=row)

            return

        tasks = df.to_dict("records")

        builder = TaskHierarchyBuilder()
        tree = builder.build_tree(tasks)

        self.insert_tree_nodes("", tree)

    # ==============================
    # INSERT TREE (FIXED)
    # ==============================
    def insert_tree_nodes(self, parent, nodes):

        columns = self.data_service.get_columns(self.sheet_name)

        for node in nodes:

            values = []
            for col in columns:
                val = node.get(col)

                # ✅ prevent NaN in UI
                if isinstance(val, float) and math.isnan(val):
                    val = None

                values.append(val)

            item = self.tree.insert(
                parent,
                "end",
                text=node.get("TaskName", ""),
                values=values
            )

            if node.get("children"):
                self.insert_tree_nodes(item, node["children"])

    # ==============================
    # REFRESH
    # ==============================
    def refresh(self):

        print("🔄 Refreshing UI...")

        for row in self.tree.get_children():
            self.tree.delete(row)

        self.load_data()

    # ==============================
    # METRICS UPDATE
    # ==============================
    def update_project_metrics(self, project_id):

        try:
            self.data_service.update_project_metrics(project_id)
        except Exception as e:
            print(f"⚠️ Metrics update failed: {e}")

    # ==============================
    # ADD RECORD
    # ==============================
    def add_record(self):

        columns = self.data_service.get_columns(self.sheet_name)

        form_columns = [
            c for c in columns
            if c not in ["TaskID", "ParentTaskID"]
        ]

        def save(data):

            data = self.clean_data(data)

            if self.sheet_name.lower() == "tasks":

                data["TaskID"] = self.data_service.generate_task_id()
                data["ParentTaskID"] = None

                tasks = self.data_service.get_sheet_data("Tasks").to_dict("records")
                tasks.append(data)

                validator = HierarchyValidator()

                try:
                    validator.validate(tasks)
                except Exception as e:
                    print(f"❌ {e}")
                    return

            self.data_service.add_row(self.sheet_name, data)

            if self.sheet_name.lower() == "tasks":
                self.update_project_metrics(data.get("ProjectID"))

            self.refresh()

        DynamicForm(
            self,
            form_columns,
            save,
            sheet_name=self.sheet_name,
            data_service=self.data_service
        )

    # ==============================
    # ADD SUBTASK (FIXED)
    # ==============================
    def add_subtask(self):

        if self.sheet_name.lower() != "tasks":
            return

        selected = self.tree.focus()

        if not selected:
            print("Select a task first")
            return

        values = self.tree.item(selected, "values")

        parent_task_id = values[0]
        project_id = values[1]

        columns = self.data_service.get_columns(self.sheet_name)

        form_columns = [
            c for c in columns
            if c not in ["TaskID", "ProjectID", "ParentTaskID"]
        ]

        def save(data):

            data = self.clean_data(data)

            data["TaskID"] = self.data_service.generate_task_id()

            # ✅ FIXED conversion
            try:
                if parent_task_id is None or str(parent_task_id).lower() in ["nan", "none", ""]:
                    data["ParentTaskID"] = None
                else:
                    val = float(parent_task_id)

                    if math.isnan(val):
                        data["ParentTaskID"] = None
                    else:
                        data["ParentTaskID"] = int(val)

            except:
                data["ParentTaskID"] = None

            data["ProjectID"] = project_id

            tasks = self.data_service.get_sheet_data("Tasks").to_dict("records")
            tasks.append(data)

            validator = HierarchyValidator()

            try:
                validator.validate(tasks)
            except Exception as e:
                print(f"❌ {e}")
                return

            self.data_service.add_row(self.sheet_name, data)

            self.update_project_metrics(project_id)

            self.refresh()

        DynamicForm(
            self,
            form_columns,
            save,
            sheet_name=self.sheet_name,
            data_service=self.data_service
        )

    # ==============================
    # EDIT RECORD
    # ==============================
    def edit_record(self):

        selected = self.tree.focus()

        if not selected:
            return

        values = self.tree.item(selected, "values")
        columns = self.data_service.get_columns(self.sheet_name)

        key_column = columns[0]
        key_value = values[0]

        def save(data):

            data = self.clean_data(data)

            if self.sheet_name.lower() == "tasks":

                tasks = self.data_service.get_sheet_data("Tasks").to_dict("records")

                for i, t in enumerate(tasks):
                    if str(t.get("TaskID")) == str(key_value):
                        tasks[i] = data

                validator = HierarchyValidator()

                try:
                    validator.validate(tasks)
                except Exception as e:
                    print(f"❌ {e}")
                    return

            self.data_service.update_row_by_id(
                self.sheet_name,
                key_column,
                key_value,
                data
            )

            if self.sheet_name.lower() == "tasks":
                self.update_project_metrics(data.get("ProjectID"))

            self.refresh()

        DynamicForm(
            self,
            columns,
            save,
            values,
            sheet_name=self.sheet_name,
            data_service=self.data_service
        )

    # ==============================
    # DELETE RECORD
    # ==============================
    def delete_record(self):

        selected = self.tree.focus()

        if not selected:
            return

        values = self.tree.item(selected, "values")
        row_index = self.tree.index(selected)

        project_id = None
        if self.sheet_name.lower() == "tasks":
            project_id = values[1]

        self.data_service.delete_row(
            self.sheet_name,
            row_index
        )

        if self.sheet_name.lower() == "tasks":
            self.update_project_metrics(project_id)

        self.refresh()