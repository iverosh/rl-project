
from dataclasses import dataclass

from evaluator.models import Task
from evaluator.runner import CodeRunner


@dataclass
class TaskEvaluation:
    task_id: str
    original: str
    extended: str
    original_time: float
    extended_time: float
    original_error: str | None = None
    extended_error: str | None = None
    extended_failed_test_index: int | None = None

    @property
    def false_pass(self) -> bool:
        return self.original == "PASS" and self.extended != "PASS"


class MBPPEvaluator:
    def __init__(self, timeout: float = 2.0):
        self.runner = CodeRunner(timeout=timeout)

    @staticmethod
    def _status(result):
        if result.timed_out:
            return "TIMEOUT"

        if result.success:
            return "PASS"

        if result.error is None:
            return "ERROR"

        return "FAIL"

    def evaluate(self, task: Task) -> TaskEvaluation:
        original = self.runner.run_tests(
            code=task.solution,
            test_imports=task.test_imports,
            test_list=task.test_list,
        )

        extended = self.runner.run_plus_tests(
            code=task.solution,
            task=task,
        )

        return TaskEvaluation(
            task_id=task.id,
            original=self._status(original),
            extended=self._status(extended),
            original_time=original.execution_time,
            extended_time=extended.execution_time,
            original_error=original.error,
            extended_error=extended.error,
            extended_failed_test_index=extended.failed_test_index,
        )
