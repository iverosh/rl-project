"""Recheck the bundled K10 solutions with Python 3.10+."""
import copy
import csv
import gzip
import json
import math
import signal
from contextlib import contextmanager
from pathlib import Path

AUDIT = Path(__file__).resolve().parent / "audit"


def arguments(task, raw):
    args = copy.deepcopy(raw)
    if task in {2, 116, 132, 222}:
        return [tuple(item) for item in args]
    if task in {63, 64, 70, 94, 120}:
        return [[tuple(item) for item in nested] for nested in args]
    if task == 75:
        return [[tuple(item) for item in args[0]], args[1]]
    if task == 106:
        return [args[0], tuple(args[1])]
    if task == 124:
        return [float(args[0]), complex(args[1])]
    return args


def matches(name, actual, expected, atol):
    if name in {'similar_elements', 'find_char_long', 'extract_singly', 'common_in_nested_lists'}:
        return set(actual) == set(expected)
    if actual == expected:
        return True
    if isinstance(expected, float) and type(actual) is float and math.isfinite(expected):
        return abs(actual - expected) <= (atol or 1e-6) + 1e-7 * abs(expected)
    return False


@contextmanager
def time_limit():
    def expired(signum, frame):
        raise TimeoutError("2-second limit")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 2)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def evaluate(row, test):
    local = {}
    exec(row['solution'], local)
    name = test['entry_point']
    original = 'PASS'
    for statement in test['test_imports']:
        exec(statement, local)
    for statement in test['test_list']:
        try:
            exec(statement, local)
        except Exception:
            original = 'FAIL'
            break

    reference = {}
    exec(test['canonical_solution'], reference)
    first_failure = ''
    extra = 'PASS'
    for i, raw in enumerate(test['plus_input']):
        try:
            with time_limit():
                expected = reference[name](*arguments(row['task_id'], raw))
        except Exception:
            extra = 'ORACLE_ERROR'
            first_failure = str(i)
            break
        try:
            with time_limit():
                actual = local[name](*arguments(row['task_id'], raw))
            ok = matches(name, actual, expected, test['atol'])
        except TimeoutError:
            extra = 'TIMEOUT'
            first_failure = str(i)
            break
        except Exception:
            ok = False
        if not ok:
            extra = 'FAIL'
            first_failure = str(i)
            break
    combined = extra if original == 'PASS' else original
    return [row['id'], row['task_id'], original, extra, combined, first_failure]


def main():
    with gzip.open(AUDIT / 'tests.json.gz', 'rt') as f:
        tests = json.load(f)
    rows = [json.loads(line) for line in (AUDIT / 'mbpp_solutions.jsonl').read_text().splitlines()]
    results = [evaluate(row, tests[str(row['task_id'])]) for row in rows]
    with (AUDIT / 'results.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['id','task_id','original','extra_only','combined','first_extra_failure_index'])
        writer.writerows(results)
    print(f"{sum(r[2] == 'PASS' for r in results)}/{len(results)} original PASS")


if __name__ == '__main__':
    main()
