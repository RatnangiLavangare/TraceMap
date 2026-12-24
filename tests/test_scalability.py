
import os
import time
import tempfile
import unittest

from analyzer.change_impact import analyze_change_impact


class TestScalability(unittest.TestCase):

    def test_project_scalability(self):

        project_sizes = [10, 50, 100]

        print("\nTraceMap Scalability Evaluation:")

        with tempfile.TemporaryDirectory() as temp_dir:

            for size in project_sizes:

                project_path = os.path.join(
                    temp_dir,
                    f"project_{size}"
                )

                os.makedirs(project_path)

                # Generate Python files
                for i in range(size):

                    file_path = os.path.join(
                        project_path,
                        f"module_{i}.py"
                    )

                    with open(
                        file_path,
                        "w",
                        encoding="utf-8"
                    ) as file:

                        if i == 0:
                            file.write(
                                "def start():\n"
                                "    return 'Start'\n"
                            )

                        else:
                            file.write(
                                f"import module_{i - 1}\n"
                                f"def function_{i}():\n"
                                f"    return module_{i - 1}\n"
                            )

                # Measure execution time
                start_time = time.perf_counter()

                impacted = analyze_change_impact(
                    project_path,
                    "module_0.py"
                )

                end_time = time.perf_counter()

                execution_time = end_time - start_time

                print("\nProject Size:", size, "files")
                print("Impacted Files:", len(impacted))
                print(
                    "Execution Time:",
                    round(execution_time, 6),
                    "seconds"
                )

                self.assertEqual(
                    len(impacted),
                    size - 1
                )


if __name__ == "__main__":
    unittest.main()
