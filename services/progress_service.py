class ProgressService:

    def safe_float(self, value):
        try:
            if value in [None, "", "nan"]:
                return 0.0
            return float(value)
        except:
            return 0.0

    def calculate_task_progress(self, tasks):

        task_map = {t["TaskID"]: t for t in tasks if t.get("TaskID")}

        def compute(task):

            children = [
                t for t in tasks
                if str(t.get("ParentTaskID")) == str(task["TaskID"])
            ]

            # Leaf task
            if not children:
                return self.safe_float(task.get("Progress"))

            # Parent task
            child_progress = [compute(child) for child in children]

            avg = sum(child_progress) / len(child_progress) if child_progress else 0

            task["Progress"] = round(avg, 2)

            return task["Progress"]

        for task in tasks:
            compute(task)

        return tasks

    def calculate_project_progress(self, tasks):

        valid_progress = [
            self.safe_float(t.get("Progress"))
            for t in tasks
        ]

        if not valid_progress:
            return 0

        return round(sum(valid_progress) / len(valid_progress), 2)