
import gzip
import json

from pathlib import Path

from evaluator.models import Task


class TaskLoader:

    def __init__(
        self,
        solutions_path: str | Path,
        tests_path: str | Path,
    ):
        self.solutions_path = Path(solutions_path)
        self.tests_path = Path(tests_path)

    def load(self) -> list[Task]:

        # Загружаем решения
        solutions = []

        with self.solutions_path.open(
            encoding="utf-8"
        ) as file:
            for line in file:
                if line.strip():
                    solutions.append(json.loads(line))

        # Загружаем тесты
        with gzip.open(
            self.tests_path,
            "rt",
            encoding="utf-8",
        ) as file:
            tests = json.load(file)

        tasks = []

        for solution in solutions:

            task_id = solution["task_id"]
            test = tests[str(task_id)]

            task = Task(
                id=solution["id"],
                task_id=task_id,
                prompt=solution["prompt"],
                entry_point=test["entry_point"],
                canonical_solution=test["canonical_solution"],
                test_list=test["test_list"],
                test_imports=test["test_imports"],
                plus_input=test["plus_input"],
                atol=test["atol"],
                solution=solution["solution"],
            )

            tasks.append(task)

        return tasks
