
def prepare_arguments(task_id: int, raw: list):
    args = raw.copy()

    if task_id in {2, 116, 132, 222}:
        return [tuple(item) for item in args]

    if task_id in {63, 64, 70, 94, 120}:
        return [[tuple(item) for item in nested] for nested in args]

    if task_id == 75:
        return [[tuple(item) for item in args[0]], args[1]]

    if task_id == 106:
        return [args[0], tuple(args[1])]

    if task_id == 124:
        return [float(args[0]), complex(args[1])]

    return args
