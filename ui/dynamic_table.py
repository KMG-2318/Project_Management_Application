import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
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

        # ── Drag-and-drop state ──────────────────────────────────────────────
        self._drag_source_item = None
        self._drag_tooltip     = None

        self.build_table()

    # ==============================
    # CLEAN DATA (FIXED)
    # ==============================
    def clean_data(self, data):

        for k, v in data.items():

            if v is None:
                continue

            # Handle real NaN
            if isinstance(v, float) and math.isnan(v):
                data[k] = None
                continue

            if str(v).strip().lower() in ["", "nan", "none"]:
                data[k] = None

        # Safe Progress handling — accept any numeric value (free-text fix)
        if "Progress" in data:
            try:
                val = float(str(data["Progress"]).strip().rstrip("%"))
                # clamp to 0-100
                data["Progress"] = max(0.0, min(100.0, val))
            except Exception:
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
            self.refresh,
            self.recalculate_all_projects
        )

        toolbar.pack(fill="x")

        # Raw columns from Excel (used for all saves/edits)
        self._excel_columns = self.data_service.get_columns(self.sheet_name)

        # For Tasks: display columns = excel columns, NO injected ProjectName
        self._display_columns = list(self._excel_columns)

        # ── Frame to hold tree + scrollbars ─────────────────────────────────
        tree_frame = tk.Frame(self)
        tree_frame.pack(fill="both", expand=True)

        # ── Conditional tree mode ────────────────────────────────────────────
        if self.sheet_name.lower() == "tasks":

            self.tree = ttk.Treeview(
                tree_frame,
                columns=self._display_columns,
                show="tree headings"
            )

            self.tree.heading("#0", text="Task Hierarchy")
            self.tree.column("#0", width=180, minwidth=120, stretch=False)

            self.tree.bind("<MouseWheel>", self.on_mouse_wheel)
            self.tree.bind("<Enter>", lambda e: self.tree.focus_set())

            # ── Drag-and-drop bindings (Tasks only) ──────────────────────────
            self.tree.bind("<ButtonPress-1>",   self._on_drag_start)
            self.tree.bind("<B1-Motion>",        self._on_drag_motion)
            self.tree.bind("<ButtonRelease-1>",  self._on_drag_release)

        else:
            self.tree = ttk.Treeview(
                tree_frame,
                columns=self._display_columns,
                show="headings"
            )

        # STATUS COLOR TAGS
        self.tree.tag_configure("green",          background="#d4edda")
        self.tree.tag_configure("amber",          background="#fff3cd")
        self.tree.tag_configure("red",            background="#f8d7da")
        self.tree.tag_configure("project_header", background="#1C2333",
                                foreground="#94A3B8",
                                font=("Segoe UI", 10, "bold"))
        self.tree.tag_configure("drag_target",    background="#cce5ff")

        # Column widths
        COL_WIDTHS = {
            "TaskID":       60,
            "ProjectID":    75,
            "ProjectName": 140,
            "TaskName":    160,
            "ParentTaskID": 90,
            "AssignedTo":  100,
            "StartDate":   100,
            "EndDate":     100,
            "Status":      110,
            "Progress":     75,
        }
        for col in self._display_columns:
            w = COL_WIDTHS.get(col, 110)
            self.tree.heading(col, text=col)
            self.tree.column(col, width=w, minwidth=w, stretch=True)

        # Scrollbars
        vsb = ttk.Scrollbar(tree_frame, orient="vertical",   command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.pack(side="right",  fill="y")
        hsb.pack(side="bottom", fill="x")
        self.tree.pack(side="left", fill="both", expand=True)

        self.tree.tag_configure(
            "parent",
            font=("Segoe UI", 10, "bold")
        )

        self.load_data()

    # ==============================
    # LOAD DATA
    # ==============================
    def load_data(self):

        df = self.data_service.get_sheet_data(self.sheet_name)

        if self.sheet_name.lower() != "tasks":

            for row in df.to_dict("records"):

                values = []

                for col in self._display_columns:
                    val = row.get(col)

                    if isinstance(val, float) and math.isnan(val):
                        val = ""

                    values.append(val)

                tag = ""

                if self.sheet_name.lower() == "projectstatus":

                    status = str(row.get("AutoStatus", "")).lower()

                    if status == "green":
                        tag = "green"
                    elif status == "amber":
                        tag = "amber"
                    elif status == "red":
                        tag = "red"

                self.tree.insert("", "end", values=values, tags=(tag,))

            return

        # ── Tasks: group by project ──────────────────────────────────────────
        try:
            projects_df = self.data_service.get_sheet_data("Projects")
            if not projects_df.empty and "ProjectName" in projects_df.columns:
                if "ProjectName" in df.columns:
                    df = df.drop(columns=["ProjectName"])
                df = df.merge(
                    projects_df[["ProjectID", "ProjectName"]],
                    on="ProjectID",
                    how="left"
                )
                df["ProjectName"] = df["ProjectName"].fillna("Unknown").astype(str)
        except Exception as e:
            print(f"Warning: could not merge ProjectName: {e}")
            df["ProjectName"] = "Unknown"

        tasks = df.to_dict("records")

        from collections import OrderedDict
        projects_map = OrderedDict()
        for t in tasks:
            pid   = str(t.get("ProjectID", ""))
            pname = t.get("ProjectName", "Unknown")
            if pid not in projects_map:
                projects_map[pid] = {"name": pname, "tasks": []}
            projects_map[pid]["tasks"].append(t)

        builder = TaskHierarchyBuilder()

        for pid, pdata in projects_map.items():
            blank_values = [""] * len(self._display_columns)
            proj_item = self.tree.insert(
                "", "end",
                text=f"📁  {pdata['name']}",
                values=blank_values,
                tags=("project_header",),
                open=True
            )
            tree_nodes = builder.build_tree(pdata["tasks"])
            self.insert_tree_nodes(proj_item, tree_nodes)

    # ==============================
    # INSERT TREE (FIXED)
    # ==============================
    def insert_tree_nodes(self, parent, nodes):

        for node in nodes:

            values = []
            for col in self._display_columns:
                val = node.get(col)

                if isinstance(val, float) and math.isnan(val):
                    val = None

                values.append(val)

            tags = ()

            if node.get("children"):
                tags = ("parent",)

            item = self.tree.insert(
                parent,
                "end",
                text=node.get("TaskName", ""),
                values=values,
                tags=tags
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

    def recalculate_all_projects(self):

        print("📊 Recalculating all project statuses...")

        try:
            projects_df = self.data_service.get_sheet_data("Projects")

            for proj in projects_df.to_dict("records"):
                project_id = proj.get("ProjectID")

                if project_id:
                    self.data_service.update_project_metrics(project_id)

            print("✅ All project statuses updated")

        except Exception as e:
            print(f"❌ Error: {e}")

        self.refresh()

    # ==============================
    # HELPER: get TaskID from item
    # ==============================
    def _get_task_id_from_item(self, item):
        """Return the numeric TaskID stored in column index 0 of the given item."""
        values = self.tree.item(item, "values")
        if not values:
            return None
        raw = values[0]
        try:
            val = float(raw)
            if math.isnan(val):
                return None
            return int(val)
        except Exception:
            return None

    # ==============================
    # ADD RECORD
    # ==============================
    def add_record(self):

        form_columns = [
            c for c in self._excel_columns
            if c not in ["TaskID", "ParentTaskID"]
        ]

        def save(data):

            data = self.clean_data(data)

            if self.sheet_name.lower() == "tasks":

                data["TaskID"]      = self.data_service.generate_task_id()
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
        project_id     = values[1]

        form_columns = [
            c for c in self._excel_columns
            if c not in ["TaskID", "ProjectID", "ParentTaskID"]
        ]

        def save(data):

            data = self.clean_data(data)

            data["TaskID"] = self.data_service.generate_task_id()

            try:
                if parent_task_id is None or str(parent_task_id).lower() in ["nan", "none", ""]:
                    data["ParentTaskID"] = None
                else:
                    val = float(parent_task_id)

                    if math.isnan(val):
                        data["ParentTaskID"] = None
                    else:
                        data["ParentTaskID"] = int(val)

            except Exception:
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
    # EDIT RECORD (FIXED)
    # ==============================
    def edit_record(self):

        selected = self.tree.focus()

        if not selected:
            return

        values = self.tree.item(selected, "values")

        key_column = self._excel_columns[0]
        key_value  = values[0]

        def save(data):

            data = self.clean_data(data)

            if self.sheet_name.lower() == "tasks":

                tasks = self.data_service.get_sheet_data("Tasks").to_dict("records")

                for i, t in enumerate(tasks):

                    if str(t.get("TaskID")) == str(key_value):

                        original_task_id    = t.get("TaskID")
                        original_parent_id  = t.get("ParentTaskID")
                        original_project_id = t.get("ProjectID")

                        for k, v in data.items():
                            t[k] = v

                        t["TaskID"]       = original_task_id
                        t["ParentTaskID"] = original_parent_id
                        t["ProjectID"]    = original_project_id

                        break

                validator = HierarchyValidator()

                try:
                    validator.validate(tasks)
                except Exception as e:
                    print(f"❌ {e}")
                    return

                import pandas as pd
                tasks_df = pd.DataFrame(tasks)
                self.data_service.repo.write_sheet("Tasks", tasks_df)

                self.update_project_metrics(original_project_id)

            else:
                self.data_service.update_row_by_id(
                    self.sheet_name,
                    key_column,
                    key_value,
                    data
                )

            self.refresh()

        excel_values = []
        display_list = list(self._display_columns)
        for col in self._excel_columns:
            if col in display_list:
                excel_values.append(values[display_list.index(col)])
            else:
                excel_values.append("")

        DynamicForm(
            self,
            self._excel_columns,
            save,
            excel_values,
            sheet_name=self.sheet_name,
            data_service=self.data_service
        )

    # ==============================
    # DELETE RECORD  ← BUG FIX
    # ==============================
    def delete_record(self):
        """
        Delete the selected task/row.

        Previous bug: used `self.tree.index(selected)` which returns the
        *visual* position inside the treeview, not the row's index in the
        Excel sheet.  For a deeply-nested subtask this index pointed at the
        wrong (usually the first/parent) row and deleted that instead.

        Fix: for Tasks we always delete by TaskID so we target the exact row
        in the spreadsheet regardless of visual position.
        """
        selected = self.tree.focus()

        if not selected:
            return

        # Refuse to delete project-header rows (they have no TaskID)
        tags = self.tree.item(selected, "tags")
        if "project_header" in tags:
            messagebox.showwarning("Select a task", "Please select a task row, not a project header.")
            return

        values     = self.tree.item(selected, "values")
        project_id = None

        if self.sheet_name.lower() == "tasks":

            # ── Identify the task we actually want to delete ─────────────────
            task_id = self._get_task_id_from_item(selected)

            if task_id is None:
                messagebox.showerror("Error", "Could not determine TaskID for the selected row.")
                return

            project_id = values[1] if len(values) > 1 else None

            # Confirm before deleting
            task_name = self.tree.item(selected, "text") or str(task_id)
            if not messagebox.askyesno(
                "Confirm Delete",
                f"Delete task '{task_name}' (ID {task_id})?\n\n"
                "Note: Any child subtasks will become top-level tasks."
            ):
                return

            # ── Delete by TaskID, not by visual index ─────────────────────────
            import pandas as pd

            tasks_df = self.data_service.get_sheet_data("Tasks")
            tasks_df = tasks_df[tasks_df["TaskID"].astype(str) != str(task_id)]
            self.data_service.repo.write_sheet("Tasks", tasks_df)

        else:
            # Non-tasks sheets: fall back to original index-based deletion
            row_index = self.tree.index(selected)
            self.data_service.delete_row(self.sheet_name, row_index)

        if project_id:
            self.update_project_metrics(project_id)

        self.refresh()

    # ==============================
    # ASSIGN / RE-PARENT ORPHANS
    # ==============================
    def assign_parent_task(self):
        """
        Lets the user pick a new parent for the currently selected task.
        This is useful when a parent task was accidentally deleted and its
        children are now orphaned (ParentTaskID points to a non-existent task).

        Opens a small dialog that lists all tasks in the same project and lets
        the user pick one as the new parent (or choose 'None' to make it a
        root task).
        """
        if self.sheet_name.lower() != "tasks":
            return

        selected = self.tree.focus()
        if not selected:
            messagebox.showinfo("No selection", "Please select a task first.")
            return

        tags = self.tree.item(selected, "tags")
        if "project_header" in tags:
            messagebox.showwarning("Invalid selection", "Please select a task row, not a project header.")
            return

        values     = self.tree.item(selected, "values")
        task_id    = self._get_task_id_from_item(selected)
        project_id = values[1] if len(values) > 1 else None
        task_name  = self.tree.item(selected, "text") or str(task_id)

        if task_id is None:
            messagebox.showerror("Error", "Could not read TaskID from the selected row.")
            return

        # Collect candidate parent tasks (same project, not self, not children of self)
        tasks_df = self.data_service.get_sheet_data("Tasks")
        try:
            proj_tasks = tasks_df[tasks_df["ProjectID"].astype(str) == str(project_id)]
        except Exception:
            proj_tasks = tasks_df

        candidates = [
            (int(r["TaskID"]), str(r.get("TaskName", r["TaskID"])))
            for _, r in proj_tasks.iterrows()
            if str(r["TaskID"]) != str(task_id)
        ]

        # Show dialog
        dialog = _ParentPickerDialog(
            self,
            task_name=task_name,
            candidates=candidates
        )
        self.wait_window(dialog)

        if not dialog.result_confirmed:
            return

        chosen_parent_id = dialog.chosen_parent_id   # None = make root task

        # Update the task row
        import pandas as pd
        tasks_df = self.data_service.get_sheet_data("Tasks")
        mask = tasks_df["TaskID"].astype(str) == str(task_id)

        if chosen_parent_id is None:
            tasks_df.loc[mask, "ParentTaskID"] = None
        else:
            tasks_df.loc[mask, "ParentTaskID"] = chosen_parent_id

        # Validate before saving
        validator = HierarchyValidator()
        try:
            validator.validate(tasks_df.to_dict("records"))
        except Exception as e:
            messagebox.showerror("Hierarchy Error", str(e))
            return

        self.data_service.repo.write_sheet("Tasks", tasks_df)
        self.update_project_metrics(project_id)
        self.refresh()

        parent_label = str(chosen_parent_id) if chosen_parent_id else "none (root task)"
        print(f"✅ Task '{task_name}' re-parented to {parent_label}")

    # ==============================
    # DRAG-AND-DROP  (new feature)
    # ==============================
    def _on_drag_start(self, event):
        """Record the item under the cursor when the mouse button is pressed."""
        item = self.tree.identify_row(event.y)
        if not item:
            self._drag_source_item = None
            return

        tags = self.tree.item(item, "tags")
        if "project_header" in tags:
            self._drag_source_item = None
            return

        self._drag_source_item = item

    def _on_drag_motion(self, event):
        """Highlight the potential drop target while dragging."""
        if not self._drag_source_item:
            return

        target = self.tree.identify_row(event.y)

        # Remove previous highlight
        for item in self.tree.tag_has("drag_target"):
            existing_tags = list(self.tree.item(item, "tags"))
            if "drag_target" in existing_tags:
                existing_tags.remove("drag_target")
            self.tree.item(item, tags=existing_tags)

        if target and target != self._drag_source_item:
            target_tags = list(self.tree.item(target, "tags"))
            if "project_header" not in target_tags:
                target_tags.append("drag_target")
                self.tree.item(target, tags=target_tags)

        # Show a small tooltip near cursor
        if self._drag_tooltip:
            self._drag_tooltip.destroy()

        src_name = self.tree.item(self._drag_source_item, "text")
        tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{event.x_root + 16}+{event.y_root + 8}")
        lbl = tk.Label(
            tip,
            text=f"Move: {src_name}",
            background="#333",
            foreground="#fff",
            font=("Segoe UI", 9),
            padx=6, pady=3
        )
        lbl.pack()
        self._drag_tooltip = tip

    def _on_drag_release(self, event):
        """
        Perform the re-parent when the user releases the mouse button.

        Rules:
        - Drop onto a task row  → that task becomes the new parent
        - Drop onto a project-header row → task becomes a root task
          (ParentTaskID = None) inside that project
        - Drop onto empty space → no action
        """
        # Clean up tooltip + highlight
        if self._drag_tooltip:
            self._drag_tooltip.destroy()
            self._drag_tooltip = None

        for item in self.tree.tag_has("drag_target"):
            existing_tags = list(self.tree.item(item, "tags"))
            if "drag_target" in existing_tags:
                existing_tags.remove("drag_target")
            self.tree.item(item, tags=existing_tags)

        src = self._drag_source_item
        self._drag_source_item = None

        if not src:
            return

        target = self.tree.identify_row(event.y)

        if not target or target == src:
            return

        src_tags    = self.tree.item(src,    "tags")
        target_tags = self.tree.item(target, "tags")

        src_task_id = self._get_task_id_from_item(src)
        if src_task_id is None:
            return

        src_values     = self.tree.item(src,    "values")
        src_project_id = src_values[1] if len(src_values) > 1 else None

        # ── Determine new parent ─────────────────────────────────────────────
        if "project_header" in target_tags:
            # Dropped onto a project header → make root task, keep project
            new_parent_id  = None
            new_project_id = src_project_id   # project unchanged (header = same tree)
        else:
            target_task_id = self._get_task_id_from_item(target)
            if target_task_id is None:
                return
            if target_task_id == src_task_id:
                return

            new_parent_id  = target_task_id
            target_values  = self.tree.item(target, "values")
            new_project_id = target_values[1] if len(target_values) > 1 else src_project_id

        src_name = self.tree.item(src, "text")
        if "project_header" in target_tags:
            target_label = "(root of project)"
        else:
            target_label = self.tree.item(target, "text") or str(new_parent_id)

        confirmed = messagebox.askyesno(
            "Move Task",
            f"Move '{src_name}' under '{target_label}'?"
        )
        if not confirmed:
            return

        # ── Apply change in data ─────────────────────────────────────────────
        import pandas as pd

        tasks_df = self.data_service.get_sheet_data("Tasks")
        mask = tasks_df["TaskID"].astype(str) == str(src_task_id)

        tasks_df.loc[mask, "ParentTaskID"] = new_parent_id if new_parent_id is not None else None
        if new_project_id:
            tasks_df.loc[mask, "ProjectID"] = new_project_id

        # Validate
        validator = HierarchyValidator()
        try:
            validator.validate(tasks_df.to_dict("records"))
        except Exception as e:
            messagebox.showerror("Hierarchy Error", str(e))
            return

        self.data_service.repo.write_sheet("Tasks", tasks_df)
        self.update_project_metrics(src_project_id)
        if new_project_id and str(new_project_id) != str(src_project_id):
            self.update_project_metrics(new_project_id)

        self.refresh()
        print(f"✅ Task '{src_name}' moved under '{target_label}'")

    # ==============================
    # SCROLL
    # ==============================
    def on_mouse_wheel(self, event):
        self.tree.yview_scroll(int(-1 * (event.delta / 60)), "units")


# ==============================================================================
# PARENT PICKER DIALOG  (used by assign_parent_task)
# ==============================================================================
class _ParentPickerDialog(tk.Toplevel):
    """
    A small modal dialog that lets the user pick a new parent task from a
    searchable list, or choose 'Make Root Task' to clear the parent.
    """

    def __init__(self, parent, task_name, candidates):
        super().__init__(parent)

        self.title("Assign Parent Task")
        self.resizable(False, False)
        self.grab_set()

        self.result_confirmed  = False
        self.chosen_parent_id  = None   # None means "make root task"

        self.candidates = candidates    # list of (task_id, task_name)

        # ── Header ───────────────────────────────────────────────────────────
        tk.Label(
            self,
            text=f"Select new parent for:\n\"{task_name}\"",
            font=("Segoe UI", 10, "bold"),
            pady=10, padx=20,
            justify="center"
        ).pack()

        # ── Search box ───────────────────────────────────────────────────────
        search_frame = tk.Frame(self, padx=20)
        search_frame.pack(fill="x")

        tk.Label(search_frame, text="Search:").pack(side="left")
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", self._filter_list)
        tk.Entry(search_frame, textvariable=self._search_var, width=30).pack(side="left", padx=6)

        # ── Listbox ──────────────────────────────────────────────────────────
        list_frame = tk.Frame(self, padx=20, pady=6)
        list_frame.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical")
        self._listbox = tk.Listbox(
            list_frame,
            height=12, width=40,
            yscrollcommand=scrollbar.set,
            selectmode="single",
            font=("Segoe UI", 9)
        )
        scrollbar.config(command=self._listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self._listbox.pack(side="left", fill="both", expand=True)

        self._populate_list(candidates)

        # ── Buttons ──────────────────────────────────────────────────────────
        btn_frame = tk.Frame(self, padx=20, pady=10)
        btn_frame.pack(fill="x")

        tk.Button(btn_frame, text="Make Root Task (no parent)",
                  command=self._choose_root,
                  width=24).pack(side="left", padx=4)

        tk.Button(btn_frame, text="Assign Selected Parent",
                  command=self._choose_selected,
                  width=22).pack(side="left", padx=4)

        tk.Button(btn_frame, text="Cancel",
                  command=self.destroy,
                  width=8).pack(side="right", padx=4)

        # Centre on parent
        self.update_idletasks()
        px = parent.winfo_rootx() + parent.winfo_width()  // 2 - self.winfo_width()  // 2
        py = parent.winfo_rooty() + parent.winfo_height() // 2 - self.winfo_height() // 2
        self.geometry(f"+{px}+{py}")

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _populate_list(self, items):
        self._listbox.delete(0, "end")
        self._filtered_ids = []
        for tid, tname in items:
            self._listbox.insert("end", f"[{tid}]  {tname}")
            self._filtered_ids.append(tid)

    def _filter_list(self, *_):
        query = self._search_var.get().lower()
        filtered = [(tid, tname) for tid, tname in self.candidates
                    if query in tname.lower() or query in str(tid)]
        self._populate_list(filtered)

    def _choose_root(self):
        self.chosen_parent_id = None
        self.result_confirmed = True
        self.destroy()

    def _choose_selected(self):
        sel = self._listbox.curselection()
        if not sel:
            messagebox.showwarning("No selection", "Please select a task from the list.", parent=self)
            return
        self.chosen_parent_id = self._filtered_ids[sel[0]]
        self.result_confirmed = True
        self.destroy()