
import os
import time
import unittest

from analyzer.change_impact import analyze_change_impact


PROJECT_PATH = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)


class TestPerformance(unittest.TestCase):

    def test_change_impact_execution_time(self):

        execution_times = []

        for run in range(10):

            start_time = time.perf_counter()

            impacted = analyze_change_impact(
                PROJECT_PATH,
                "sample_project/tax.py"
            )

            end_time = time.perf_counter()

            execution_time = end_time - start_time

            execution_times.append(execution_time)

            self.assertEqual(len(impacted), 7)

        average_time = sum(execution_times) / len(execution_times)

        minimum_time = min(execution_times)

        maximum_time = max(execution_times)

        print("\nTraceMap Performance Evaluation:")
        print("Total Runs:", len(execution_times))
        print("Impacted Files:", len(impacted))

        print(
            "Average Execution Time:",
            round(average_time, 6),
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


if __name__ == "__main__":
    unittest.main()
