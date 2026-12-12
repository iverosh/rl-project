"""Recheck the bundled K10 solutions with Python 3.10+."""
import copy
import csv
import gzip
import json
import math
from pathlib import Path

AUDIT = Path(__file__).resolve().parent / "audit"


def arguments(task, raw):
    args = copy.deepcopy(raw)
    if task in {2, 132, 222}:
        return [tuple(item) for item in args]
    if task in {63, 64, 70, 94}:
        return [[tuple(item) for item in nested] for nested in args]
    if task == 75:
        return [[tuple(item) for item in args[0]], args[1]]
    return args


def matches(name, actual, expected, atol):
    if name in {'similar_elements', 'find_char_long', 'extract_singly'}:
        return set(actual) == set(expected)
    if actual == expected:
        return True
    if isinstance(expected, float) and type(actual) is float and math.isfinite(expected):
        return abs(actual - expected) <= (atol or 1e-6) + 1e-7 * abs(expected)
    return False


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
    for i, raw in enumerate(test['plus_input']):
        expected = reference[name](*arguments(row['task_id'], raw))
        try:
            actual = local[name](*arguments(row['task_id'], raw))
            ok = matches(name, actual, expected, test['atol'])
        except Exception:
            ok = False
        if not ok:
            first_failure = str(i)
            break
    extra = 'FAIL' if first_failure else 'PASS'
    combined = 'PASS' if original == extra == 'PASS' else 'FAIL'
    return [row['id'], row['task_id'], original, extra, combined, first_failure]


def main():
    with gzip.open(AUDIT / 'tests.json.gz', 'rt') as f:
        tests = json.load(f)
    rows = [json.loads(line) for line in (AUDIT / 'slice.jsonl').read_text().splitlines()]
    results = [evaluate(row, tests[str(row['task_id'])]) for row in rows]
    with (AUDIT / 'results.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['id','task_id','original','extra_only','combined','first_extra_failure_index'])
        writer.writerows(results)
    print(f"{sum(r[2] == 'PASS' for r in results)}/{len(results)} original PASS")


if __name__ == '__main__':
    main()
