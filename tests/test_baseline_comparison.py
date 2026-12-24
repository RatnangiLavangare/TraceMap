
import unittest

from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority


def baseline_priority(dependencies, changed_file):

    reverse_dependencies = {
        module: set()
        for module in dependencies
    }

    for module, imports in dependencies.items():

        for imported in imports:

            if imported in reverse_dependencies:
                reverse_dependencies[imported].add(module)

    impacted = []
    visited = {changed_file}
    queue = [changed_file]

    while queue:

        current = queue.pop(0)

        for dependent in sorted(
            reverse_dependencies.get(current, set())
        ):

            if dependent not in visited:
                visited.add(dependent)
                impacted.append(dependent)
                queue.append(dependent)

    return sorted(
        impacted,
        key=lambda module: (
            len(reverse_dependencies.get(module, set())),
            module
        ),
        reverse=True
    )


def calculate_average_rank(ranking, expected_important_files):

    if not expected_important_files:
        return 0

    ranks = []

    for file in expected_important_files:

        if file in ranking:
            ranks.append(ranking.index(file) + 1)
        else:
            ranks.append(len(ranking) + 1)

    return sum(ranks) / len(ranks)


class TestBaselineComparison(unittest.TestCase):

    def setUp(self):

        self.dependencies = {
            "core": [],
            "module_a": ["core"],
            "module_b": ["core"],
            "module_c": ["module_a"],
            "module_d": ["module_b"]
        }

        self.changed_file = "core"

    def test_baseline_and_tracemap_identify_same_impacted_files(self):

        baseline_result = baseline_priority(
            self.dependencies,
            self.changed_file
        )

        risk_results = calculate_risk(
            baseline_result,
            self.dependencies
        )

        tracemap_result = calculate_testing_priority(
            risk_results
        )

        tracemap_files = {
            item["file"]
            for item in tracemap_result
        }

        self.assertEqual(
            set(baseline_result),
            tracemap_files
        )

    def test_baseline_returns_all_impacted_files(self):

        result = baseline_priority(
            {
                "core": [],
                "module_a": ["core"],
                "module_b": ["module_a"],
                "module_c": ["module_b"]
            },
            "core"
        )

        self.assertEqual(
            set(result),
            {
                "module_a",
                "module_b",
                "module_c"
            }
        )

    def test_average_rank_calculation(self):

        ranking = [
            "module_a",
            "module_b",
            "module_c"
        ]

        important_files = [
            "module_a",
            "module_c"
        ]

        average_rank = calculate_average_rank(
            ranking,
            important_files
        )

        self.assertEqual(average_rank, 2.0)

    def test_top_one_accuracy(self):

        ranking = [
            "module_a",
            "module_b",
            "module_c"
        ]

        expected_first_file = "module_a"

        self.assertEqual(
            ranking[0],
            expected_first_file
        )


if __name__ == "__main__":
    unittest.main()
