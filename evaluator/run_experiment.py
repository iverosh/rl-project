
import csv
from pathlib import Path

from evaluator.loader import TaskLoader
from evaluator.evaluator import MBPPEvaluator


def main():
    loader = TaskLoader(
        solutions_path="audit/mbpp_solutions.jsonl",
        tests_path="audit/tests.json.gz",
    )

    tasks = loader.load()
    evaluator = MBPPEvaluator(timeout=2.0)

    results = []

    for index, task in enumerate(tasks, start=1):
        result = evaluator.evaluate(task)
        results.append(result)

        print(
            f"[{index}/{len(tasks)}] {result.task_id}: "
            f"original={result.original}, "
            f"extended={result.extended}, "
            f"false_pass={result.false_pass}"
        )

    output_path = Path("audit/evaluation_results.csv")

    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "task_id",
                "original",
                "extended",
                "false_pass",
                "extended_failed_test_index",
                "original_time",
                "extended_time",
                "original_error",
                "extended_error",
            ],
        )

        writer.writeheader()

        for result in results:
            writer.writerow({
                "task_id": result.task_id,
                "original": result.original,
                "extended": result.extended,
                "false_pass": result.false_pass,
                "original_time": result.original_time,
                "extended_time": result.extended_time,
                "original_error": result.original_error,
                "extended_error": result.extended_error,
                "extended_failed_test_index": result.extended_failed_test_index,
            })

    original_passes = sum(r.original == "PASS" for r in results)
    extended_passes = sum(r.extended == "PASS" for r in results)
    false_passes = sum(r.false_pass for r in results)

    false_pass_rate = (
        false_passes / original_passes
        if original_passes else 0.0
    )

    print("\n=== EXPERIMENT SUMMARY ===")
    print("Total tasks:", len(results))
    print("Original passes:", original_passes)
    print("Extended passes:", extended_passes)
    print("False passes:", false_passes)
    print(f"False Pass Rate: {false_pass_rate:.2%}")
    print("Results saved to:", output_path)


if __name__ == "__main__":
    main()
