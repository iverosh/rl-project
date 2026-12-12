"""Rebuild the checked-in audit inputs from the two published dataset files."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

AUDIT = Path(__file__).resolve().parent / "audit"


def read_snapshot(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Dataset snapshot differs from the documented version: {path}")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sanitized_mbpp", type=Path)
    parser.add_argument("mbpp_plus_gz", type=Path)
    args = parser.parse_args()
    mbpp = read_snapshot(args.sanitized_mbpp, "ca95deaa9a01ef0a6f439f88bcf0dd3db3563d22f22aad6cae04ebb9a8d8c8e9")
    plus = read_snapshot(args.mbpp_plus_gz, "af43697e8791c4c149bdfd6b489d8b5412507551ac20e28a439f650b8225db63")
    base = {row["task_id"]: row for row in json.loads(mbpp)}
    extended = {int(row["task_id"].split("/")[-1]): row
                for row in map(json.loads, gzip.decompress(plus).splitlines())}
    solutions = []
    tests = {}
    for task in sorted(base.keys() & extended.keys())[:100]:
        row = base[task]
        solutions.append({"id": f"MBPP-{task}", "task_id": task, "prompt": row["prompt"],
                          "solution": row["code"], "source": "google-research/mbpp/sanitized-mbpp.json#code"})
        tests[task] = {key: extended[task][key]
                       for key in ("entry_point", "canonical_solution", "plus_input", "atol")}
        tests[task].update(test_imports=row["test_imports"], test_list=row["test_list"])
    with (AUDIT / "mbpp_solutions.jsonl").open("w", encoding="utf-8") as output:
        for row in solutions:
            print(json.dumps(row, ensure_ascii=False), file=output)
    (AUDIT / "tests.json.gz").write_bytes(gzip.compress(json.dumps(tests).encode(), mtime=0))


if __name__ == "__main__":
    main()
