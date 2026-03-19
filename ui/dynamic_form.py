import tkinter as tk
from tkinter import ttk
from tkcalendar import DateEntry


class DynamicForm(tk.Toplevel):

    def __init__(
        self,
        parent,
        columns,
        submit_callback,
        existing_data=None,
        sheet_name=None,
        data_service=None
    ):

        super().__init__(parent)

        self.title("Record Form")

        self.entries = {}
        self.submit_callback = submit_callback
        self.sheet_name = sheet_name
        self.data_service = data_service

        for i, col in enumerate(columns):

            ttk.Label(self, text=col).grid(row=i, column=0, padx=10, pady=5)

            # ==========================
            # ParentTask Dropdown
            # ==========================
            if col == "ParentTaskID" and self.sheet_name == "Tasks":

                entry = ttk.Combobox(self, state="readonly")

                if self.data_service:

                    tasks_df = self.data_service.get_sheet_data("Tasks")

                    options = []

                    for _, row in tasks_df.iterrows():

                        task_id = row.get("TaskID")
                        name = row.get("TaskName")

                        if task_id and name:
                            try:
                                options.append(f"{int(task_id)} - {name}")
                            except:
                                pass

                    entry["values"] = options

            # ==========================
            # Status Dropdown
            # ==========================
            elif col.lower() == "status":

                entry = ttk.Combobox(
                    self,
                    values=[
                        "Not Started",
                        "In Progress",
                        "Completed",
                        "Blocked"
                    ],
                    state="readonly"
                )

            # ==========================
            # AssignedTo Dropdown
            # ==========================
            elif col.lower() == "assignedto":

                entry = ttk.Combobox(
                    self,
                    values=[
                        "Kartikey",
                        "Ravi",
                        "Aman",
                        "Sumit"
                    ],
                    state="readonly"
                )
            
            elif col.lower() == "progress":

                entry = ttk.Combobox(
                    self,
                    values=[i for i in range(0, 101, 10)],  
                    state="readonly"
                )

            # ==========================
            # Date Picker
            # ==========================
            elif "date" in col.lower():

                entry = DateEntry(self, date_pattern="yyyy-mm-dd", width=18)

            # ==========================
            # Default Input
            # ==========================
            else:
                entry = ttk.Entry(self)

            entry.grid(row=i, column=1, padx=10, pady=5)

            # Fill existing data
            if existing_data:
                try:
                    entry.delete(0, "end")
                    entry.insert(0, str(existing_data[i]))
                except:
                    pass

            self.entries[col] = entry

        ttk.Button(
            self,
            text="Save",
            command=self.submit
        ).grid(row=len(columns), column=0, columnspan=2, pady=10)

    # ==========================
    # SUBMIT
    # ==========================
    def submit(self):

        data = {}

        for col, entry in self.entries.items():

            value = entry.get()

            if col == "ParentTaskID" and value:
                try:
                    value = int(value.split(" - ")[0])
                except:
                    value = None

            data[col] = value

        # Prevent self-parent
        if self.sheet_name == "Tasks":

            parent_id = data.get("ParentTaskID")
            task_id = data.get("TaskID")

            if parent_id and task_id and parent_id == task_id:
                print("❌ Task cannot be its own parent")
                return

        self.submit_callback(data)
        self.destroy()