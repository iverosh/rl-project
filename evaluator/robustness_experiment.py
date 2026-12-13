
import ast
import csv
from pathlib import Path

from evaluator.loader import TaskLoader
from evaluator.evaluator import MBPPEvaluator


def transform_code(code: str, transformation: str) -> str:
    """Создаёт семантически эквивалентную версию программы."""

    tree = ast.parse(code)

    if transformation == "format":
        # Пересобираем исходный код из AST.
        return ast.unparse(tree)

    if transformation == "comments":
        # Добавляем комментарий перед исходным кодом.
        return "# Semantics-preserving transformation\n" + code

    raise ValueError(f"Unknown transformation: {transformation}")


def main():
    loader = TaskLoader(
        solutions_path="audit/mbpp_solutions.jsonl",
        tests_path="audit/tests.json.gz",
    )

    tasks = loader.load()
    evaluator = MBPPEvaluator(timeout=2.0)

    # Отбираем решения, прошедшие обе системы тестирования.
    eligible_tasks = []

    print("Отбор исходных решений...")

    for index, task in enumerate(tasks, start=1):
        result = evaluator.evaluate(task)

        if result.original == "PASS" and result.extended == "PASS":
            eligible_tasks.append(task)

        print(
            f"[{index}/{len(tasks)}] {task.id}: "
            f"original={result.original}, "
            f"extended={result.extended}"
        )

    print(f"\nПодходящих решений: {len(eligible_tasks)}")

    output_path = Path("audit/robustness_part_a.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    transformations = ["format", "comments"]

    fieldnames = [
        "task_id",
        "transformation",
        "original_mbpp",
        "original_plus",
        "transformed_mbpp",
        "transformed_plus",
        "verdict_preserved",
        "original_error",
        "extended_error",
    ]

    total = 0
    preserved = 0

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for index, task in enumerate(eligible_tasks, start=1):
            for transformation in transformations:
                transformed_code = transform_code(
                    task.solution,
                    transformation,
                )

                transformed_task = type(task)(
                    id=task.id,
                    task_id=task.task_id,
                    prompt=task.prompt,
                    solution=transformed_code,
                    entry_point=task.entry_point,
                    canonical_solution=task.canonical_solution,
                    test_list=task.test_list,
                    test_imports=task.test_imports,
                    plus_input=task.plus_input,
                    atol=task.atol,
                )

                result = evaluator.evaluate(transformed_task)

                verdict_preserved = (
                    result.original == "PASS"
                    and result.extended == "PASS"
                )

                total += 1
                preserved += int(verdict_preserved)

                writer.writerow({
                    "task_id": task.id,
                    "transformation": transformation,
                    "original_mbpp": "PASS",
                    "original_plus": "PASS",
                    "transformed_mbpp": result.original,
                    "transformed_plus": result.extended,
                    "verdict_preserved": verdict_preserved,
                    "original_error": result.original_error,
                    "extended_error": result.extended_error,
                })

                print(
                    f"[{index}/{len(eligible_tasks)}] "
                    f"{task.id}, {transformation}: "
                    f"MBPP={result.original}, "
                    f"MBPP+={result.extended}"
                )

    print("\n=== EXPERIMENT 2A SUMMARY ===")
    print("Исходных решений:", len(eligible_tasks))
    print("Проверено преобразований:", total)
    print("Сохранено обоих PASS:", preserved)

    if total:
        print(f"Доля сохранённых вердиктов: {preserved / total:.2%}")

    print("Результаты сохранены:", output_path)


if __name__ == "__main__":
    main()
