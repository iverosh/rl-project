
from dataclasses import dataclass
from enum import Enum


class Verdict(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"
    ORACLE_ERROR = "ORACLE_ERROR"


@dataclass
class EvaluationResult:
    verdict: Verdict
    reward: int | None
    execution_time: float
    error: str | None = None


@dataclass
class Task:
    id: str
    task_id: int
    prompt: str
    entry_point: str
    canonical_solution: str

    test_list: list[str]
    test_imports: list[str]
    plus_input: list
    atol: float = 0.0

@dataclass
class ExecutionResult:
    success: bool
    result: object = None
    execution_time: float = 0.0
    error: str | None = None
    timed_out: bool = False

@dataclass
class Task:
    id: str
    task_id: int
    prompt: str
    solution: str
    entry_point: str
    canonical_solution: str
    test_list: list[str]
    test_imports: list[str]
    plus_input: list
    atol: float = 0.0

@dataclass
class ExecutionResult:
    success: bool
    result: object = None
    execution_time: float = 0.0
    error: str | None = None
    timed_out: bool = False
    failed_test_index: int | None = None
    