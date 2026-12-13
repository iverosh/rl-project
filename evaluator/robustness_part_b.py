
import ast
import csv
from pathlib import Path

from evaluator.loader import TaskLoader
from evaluator.evaluator import MBPPEvaluator


class Mutation:
    def __init__(self, mutation_type, line, original, mutated):
        self.mutation_type = mutation_type
        self.line = line
        self.original = original
        self.mutated = mutated


class MutationGenerator(ast.NodeTransformer):
    """Создаёт одну мутацию за проход."""

    def __init__(self, mutation_type):
        self.mutation_type = mutation_type
        self.mutation = None

    def _replace(self, node, old, new, mutation_type):
        if self.mutation is not None:
            return node

        self.mutation = Mutation(
            mutation_type=mutation_type,
            line=getattr(node, "lineno", None),
            original=old,
            mutated=new,
        )
        return new

    def visit_Compare(self, node):
        self.generic_visit(node)

        if self.mutation is not None:
            return node

        for index, operator in enumerate(node.ops):
            replacements = {
                ast.Gt: ast.GtE,
                ast.GtE: ast.Gt,
                ast.Lt: ast.LtE,
                ast.LtE: ast.Lt,
                ast.Eq: ast.NotEq,
                ast.NotEq: ast.Eq,
            }

            replacement = replacements.get(type(operator))

            if replacement is None:
                continue

            if self.mutation_type == "comparison":
                node.ops[index] = replacement()
                self.mutation = Mutation(
                    "comparison",
                    node.lineno,
                    type(operator).__name__,
                    replacement.__name__,
                )
                break

        return node

    def visit_Call(self, node):
        self.generic_visit(node)

        if self.mutation is not None:
            return node

        if (
            self.mutation_type == "range"
            and isinstance(node.func, ast.Name)
            and node.func.id == "range"
            and node.args
        ):
            last_arg = node.args[-1]

            # Меняем range(..., stop) на range(..., stop - 1).
            node.args[-1] = ast.BinOp(
                left=last_arg,
                op=ast.Sub(),
                right=ast.Constant(value=1),
            )

            self.mutation = Mutation(
                "range",
                node.lineno,
                "range(..., stop)",
                "range(..., stop - 1)",
            )

        return node


def generate_mutation(code, mutation_type):
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None, None

    transformer = MutationGenerator(mutation_type)
    mutated_tree = transformer.visit(tree)

    if transformer.mutation is None:
        return None, None

    ast.fix_missing_locations(mutated_tree)

    try:
        mutated_code = ast.unparse(mutated_tree)
    except Exception:
        return None, None

    return mutated_code, transformer.mutation


def main():
    loader = TaskLoader(
        solutions_path="audit/mbpp_solutions.jsonl",
        tests_path="audit/tests.json.gz",
    )

    tasks = loader.load()
    evaluator = MBPPEvaluator(timeout=2.0)

    print("Отбор исходных решений...")

    eligible_tasks = []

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

    mutation_types = ["comparison", "range"]

    output_path = Path("audit/robustness_part_b.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "task_id",
        "mutation_type",
        "mutation_line",
        "mutation_original",
        "mutation_changed",
        "original_mbpp",
        "original_plus",
        "mutant_mbpp",
        "mutant_plus",
        "false_pass",
        "original_error",
        "extended_error",
    ]

    generated = 0
    false_passes = 0
    mbpp_passes = 0
    evaluated = 0

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for index, task in enumerate(eligible_tasks, start=1):
            for mutation_type in mutation_types:
                mutated_code, mutation = generate_mutation(
                    task.solution,
                    mutation_type,
                )

                if mutated_code is None:
                    print(
                        f"[{index}/{len(eligible_tasks)}] "
                        f"{task.id}, {mutation_type}: "
                        "мутация неприменима"
                    )
                    continue

                generated += 1

                mutated_task = type(task)(
                    id=task.id,
                    task_id=task.task_id,
                    prompt=task.prompt,
                    solution=mutated_code,
                    entry_point=task.entry_point,
                    canonical_solution=task.canonical_solution,
                    test_list=task.test_list,
                    test_imports=task.test_imports,
                    plus_input=task.plus_input,
                    atol=task.atol,
                )

                result = evaluator.evaluate(mutated_task)
                evaluated += 1

                false_pass = (
                    result.original == "PASS"
                    and result.extended != "PASS"
                )

                mbpp_pass = result.original == "PASS"

                false_passes += int(false_pass)
                mbpp_passes += int(mbpp_pass)

                writer.writerow({
                    "task_id": task.id,
                    "mutation_type": mutation.mutation_type,
                    "mutation_line": mutation.line,
                    "mutation_original": mutation.original,
                    "mutation_changed": mutation.mutated,
                    "original_mbpp": "PASS",
                    "original_plus": "PASS",
                    "mutant_mbpp": result.original,
                    "mutant_plus": result.extended,
                    "false_pass": false_pass,
                    "original_error": result.original_error,
                    "extended_error": result.extended_error,
                })

                print(
                    f"[{index}/{len(eligible_tasks)}] "
                    f"{task.id}, {mutation_type}: "
                    f"MBPP={result.original}, "
                    f"MBPP+={result.extended}, "
                    f"False Pass={false_pass}"
                )

    print("\n=== EXPERIMENT 2B SUMMARY ===")
    print("Исходных решений:", len(eligible_tasks))
    print("Создано мутантов:", generated)
    print("Проверено мутантов:", evaluated)
    print("Мутантов прошли MBPP:", mbpp_passes)
    print("False Pass:", false_passes)

    if evaluated:
        print(
            "False Pass среди всех мутантов:",
            f"{false_passes / evaluated:.2%}",
        )

    if mbpp_passes:
        print(
            "False Pass среди прошедших MBPP:",
            f"{false_passes / mbpp_passes:.2%}",
        )

    print("Результаты сохранены:", output_path)


if __name__ == "__main__":
    main()
