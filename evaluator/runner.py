
import multiprocessing as mp
import time
import traceback

from evaluator.models import ExecutionResult

def _single_plus_test_worker(
    code,
    canonical_solution,
    entry_point,
    args,
    atol,
    connection,
):
    from evaluator.comparison import results_match

    try:
        solution_namespace = {}
        reference_namespace = {}

        exec(code, solution_namespace)
        exec(canonical_solution, reference_namespace)

        actual_function = solution_namespace[entry_point]
        reference_function = reference_namespace[entry_point]

        connection.send({"status": "READY"})

        # Фаза 1: эталонная функция.
        command = connection.recv()

        if command != "RUN_REFERENCE":
            return

        try:
            expected = reference_function(*args)
        except BaseException:
            connection.send({
                "status": "ORACLE_ERROR",
                "error": traceback.format_exc(),
            })
            return

        connection.send({"status": "REFERENCE_DONE"})

        # Фаза 2: проверяемая функция.
        command = connection.recv()

        if command != "RUN_SOLUTION":
            return

        try:
            actual = actual_function(*args)
        except BaseException:
            connection.send({
                "status": "FAIL",
                "error": traceback.format_exc(),
            })
            return

        success = results_match(
            entry_point,
            actual,
            expected,
            atol,
        )

        connection.send({
            "status": "PASS" if success else "FAIL",
            "error": None if success else "Result mismatch",
        })

    except BaseException:
        try:
            connection.send({
                "status": "ERROR",
                "error": traceback.format_exc(),
            })
        except Exception:
            pass

    finally:
        connection.close()


def _worker(code, entry_point, args, kwargs, connection):
    """Выполняет пользовательский код в дочернем процессе."""

    try:
        namespace = {}

        exec(code, namespace)

        if entry_point not in namespace:
            raise NameError(
                f"Function '{entry_point}' not found"
            )

        function = namespace[entry_point]
        result = function(*args, **kwargs)

        connection.send({
            "success": True,
            "result": result,
            "error": None,
        })

    except BaseException:
        try:
            connection.send({
                "success": False,
                "result": None,
                "error": traceback.format_exc(),
            })
        except Exception:
            pass

    finally:
        connection.close()

def _tests_worker(code, test_imports, test_list, connection):
    try:
        namespace = {}

        # Выполняем решение
        exec(code, namespace)

        # Выполняем необходимые импорты
        for statement in test_imports:
            exec(statement, namespace)

        # Выполняем оригинальные тесты
        for index, statement in enumerate(test_list):
            try:
                exec(statement, namespace)
            except BaseException as exc:
                connection.send({
                    "success": False,
                    "failed_test_index": index,
                    "error": traceback.format_exc(),
                })
                return

        connection.send({
            "success": True,
            "failed_test_index": None,
            "error": None,
        })

    except BaseException:
        connection.send({
            "success": False,
            "failed_test_index": None,
            "error": traceback.format_exc(),
        })

    finally:
        connection.close()


def _plus_worker(
    code,
    canonical_solution,
    entry_point,
    raw_inputs,
    task_id,
    atol,
    connection,
):
    from evaluator.arguments import prepare_arguments
    from evaluator.comparison import results_match

    try:
        solution_namespace = {}
        reference_namespace = {}

        exec(code, solution_namespace)
        exec(canonical_solution, reference_namespace)

        if entry_point not in solution_namespace:
            raise NameError(f"Function {entry_point!r} not found")

        if entry_point not in reference_namespace:
            raise NameError(f"Reference function {entry_point!r} not found")

        actual_function = solution_namespace[entry_point]
        reference_function = reference_namespace[entry_point]

        for index, raw in enumerate(raw_inputs):
            args = prepare_arguments(task_id, raw)

            expected = reference_function(*args)
            actual = actual_function(*args)

            if not results_match(entry_point, actual, expected, atol):
                connection.send({
                    "success": False,
                    "failed_test_index": index,
                    "error": "Result mismatch",
                })
                return

        connection.send({
            "success": True,
            "failed_test_index": None,
            "error": None,
        })

    except BaseException:
        connection.send({
            "success": False,
            "failed_test_index": None,
            "error": traceback.format_exc(),
        })

    finally:
        connection.close()



class CodeRunner:

    def __init__(self, timeout: float = 2.0):
        self.timeout = timeout
        self.context = mp.get_context("spawn")

    def run(
        self,
        code: str,
        entry_point: str,
        args: tuple = (),
        kwargs: dict | None = None,
    ) -> ExecutionResult:

        kwargs = kwargs or {}

        recv_conn, send_conn = self.context.Pipe(
            duplex=False
        )

        process = self.context.Process(
            target=_worker,
            args=(
                code,
                entry_point,
                args,
                kwargs,
                send_conn,
            ),
        )

        start_time = time.perf_counter()

        try:
            process.start()
            send_conn.close()

            if not recv_conn.poll(self.timeout):
                if process.is_alive():
                    process.terminate()
                    process.join()

                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error="Execution timeout",
                        timed_out=True,
                    )

            if recv_conn.poll():
                data = recv_conn.recv()
                process.join()

                return ExecutionResult(
                    success=data["success"],
                    result=data["result"],
                    execution_time=time.perf_counter() - start_time,
                    error=data["error"],
                )

            process.join()

            return ExecutionResult(
                success=False,
                execution_time=time.perf_counter() - start_time,
                error=f"Process exited with code {process.exitcode}",
            )

        except Exception as exc:
            if process.is_alive():
                process.terminate()
                process.join()

            return ExecutionResult(
                success=False,
                execution_time=time.perf_counter() - start_time,
                error=str(exc),
            )

        finally:
            recv_conn.close()
            send_conn.close()

    def run_tests(self, code, test_imports, test_list):
        recv_conn, send_conn = self.context.Pipe(duplex=False)

        process = self.context.Process(
            target=_tests_worker,
            args=(code, test_imports, test_list, send_conn),
        )

        start_time = time.perf_counter()

        try:
            process.start()
            send_conn.close()

            if not recv_conn.poll(self.timeout):
                if process.is_alive():
                    process.terminate()
                    process.join()

                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error="Execution timed out",
                        timed_out=True,
                    )

            if recv_conn.poll():
                data = recv_conn.recv()
                process.join()

                return ExecutionResult(
                    success=data["success"],
                    execution_time=time.perf_counter() - start_time,
                    error=data["error"],
                )

            process.join()

            return ExecutionResult(
                success=False,
                execution_time=time.perf_counter() - start_time,
                error=f"Process exited with code {process.exitcode}",
            )

        except Exception:
            if process.is_alive():
                process.terminate()
                process.join()

            return ExecutionResult(
                success=False,
                execution_time=time.perf_counter() - start_time,
                error=traceback.format_exc(),
            )

        finally:
            recv_conn.close()
            send_conn.close()

    
    def run_plus_tests(self, code, task):
        from evaluator.arguments import prepare_arguments

        start_time = time.perf_counter()

        for index, raw in enumerate(task.plus_input):
            args = prepare_arguments(task.task_id, raw)

            recv_conn, send_conn = self.context.Pipe(duplex=True)

            process = self.context.Process(
                target=_single_plus_test_worker,
                args=(
                    code,
                    task.canonical_solution,
                    task.entry_point,
                    args,
                    task.atol,
                    send_conn,
                ),
            )

            try:
                process.start()
                send_conn.close()

                # Ожидаем инициализацию.
                if not recv_conn.poll(10.0):
                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error="Worker initialization timed out",
                        failed_test_index=index,
                    )

                message = recv_conn.recv()

                if message["status"] != "READY":
                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error=message.get("error"),
                        failed_test_index=index,
                    )

                # Фаза 1: эталонная функция.
                recv_conn.send("RUN_REFERENCE")

                if not recv_conn.poll(self.timeout):
                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error="Reference execution timed out",
                        timed_out=True,
                        failed_test_index=index,
                    )

                message = recv_conn.recv()

                if message["status"] != "REFERENCE_DONE":
                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error=message.get("error"),
                        failed_test_index=index,
                    )

                # Фаза 2: проверяемая функция.
                recv_conn.send("RUN_SOLUTION")

                if not recv_conn.poll(self.timeout):
                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error="Solution execution timed out",
                        timed_out=True,
                        failed_test_index=index,
                    )

                message = recv_conn.recv()

                if message["status"] != "PASS":
                    return ExecutionResult(
                        success=False,
                        execution_time=time.perf_counter() - start_time,
                        error=message.get("error"),
                        failed_test_index=index,
                    )

            finally:
                recv_conn.close()
                send_conn.close()

                if process.is_alive():
                    process.terminate()

                process.join()

        return ExecutionResult(
            success=True,
            execution_time=time.perf_counter() - start_time,
        )
