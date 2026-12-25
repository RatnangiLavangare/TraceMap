
import os
import time
import statistics
import tempfile
import unittest

from analyzer.change_impact import analyze_change_impact


class TestScalability(unittest.TestCase):

    def test_project_scalability(self):

        project_sizes = [10, 50, 100, 500]

        number_of_runs = 10
        warmup_runs = 2

        print("\nTraceMap Scalability Evaluation")
        print("=" * 60)

        with tempfile.TemporaryDirectory() as temp_dir:

            for size in project_sizes:

                project_path = os.path.join(
                    temp_dir,
                    f"project_{size}"
                )

                os.makedirs(project_path)

                # Generate chain dependency project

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

                # Warm-up runs

                for _ in range(warmup_runs):

                    analyze_change_impact(
                        project_path,
                        "module_0.py"
                    )

                execution_times = []

                impacted = []

                # Measured runs

                for _ in range(number_of_runs):

                    start_time = time.perf_counter()

                    impacted = analyze_change_impact(
                        project_path,
                        "module_0.py"
                    )

                    end_time = time.perf_counter()

                    execution_times.append(
                        end_time - start_time
                    )

                    self.assertEqual(
                        len(impacted),
                        size - 1
                    )

                # Calculate performance metrics

                average_time = statistics.mean(
                    execution_times
                )

                median_time = statistics.median(
                    execution_times
                )

                minimum_time = min(execution_times)

                maximum_time = max(execution_times)

                # Display results

                print("\nProject Size:", size, "files")

                print(
                    "Impacted Files:",
                    len(impacted)
                )

                print(
                    "Average Execution Time:",
                    round(average_time, 6),
                    "seconds"
                )

                print(
                    "Median Execution Time:",
                    round(median_time, 6),
                    "seconds"
                )

                print(
                    "Minimum Execution Time:",
                    round(minimum_time, 6),
                    "seconds"
                )

                print(
                    "Maximum Execution Time:",
                    round(maximum_time, 6),
                    "seconds"
                )

                print("-" * 60)


if __name__ == "__main__":
    unittest.main()
