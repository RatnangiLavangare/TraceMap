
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

        for dependent in reverse_dependencies.get(current, set()):

            if dependent not in visited:

                visited.add(dependent)
                impacted.append(dependent)
                queue.append(dependent)

    return sorted(
        impacted,
        key=lambda module: len(
            reverse_dependencies.get(module, set())
        ),
        reverse=True
    )


class TestBaselineComparison(unittest.TestCase):

    def test_baseline_and_tracemap_identify_same_impacted_files(self):

        dependencies = {
            "core": [],
            "module_a": ["core"],
            "module_b": ["core"],
            "module_c": ["module_a"],
            "module_d": ["module_b"]
        }

        baseline_result = baseline_priority(
            dependencies,
            "core"
        )

        risk_results = calculate_risk(
            baseline_result,
            dependencies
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

        dependencies = {
            "core": [],
            "module_a": ["core"],
            "module_b": ["module_a"],
            "module_c": ["module_b"]
        }

        result = baseline_priority(
            dependencies,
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


if __name__ == "__main__":
    unittest.main()
