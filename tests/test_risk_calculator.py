
import unittest

from risk_engine.risk_calculator import calculate_risk


class TestRiskCalculator(unittest.TestCase):

    def test_empty_impacted_files(self):

        result = calculate_risk([], {})

        self.assertEqual(result, [])

    def test_risk_score_calculation(self):

        impacted_files = ["main.py"]

        dependencies = {
            "main.py": ["file1", "file2"],
            "file1": [],
            "file2": []
        }

        result = calculate_risk(
            impacted_files,
            dependencies
        )

        self.assertEqual(result[0]["risk_score"], 25)
        self.assertEqual(result[0]["risk_level"], "Low")

    def test_high_risk_level(self):

        dependencies = {
            "core": ["d1", "d2", "d3", "d4", "d5"],
            "d1": ["core"],
            "d2": ["core"],
            "d3": ["core"],
            "d4": ["core"],
            "d5": [],
            "t1": ["d1"],
            "t2": ["d1"],
            "t3": ["d1"],
            "t4": ["d1"]
        }

        result = calculate_risk(
            ["core"],
            dependencies
        )

        self.assertEqual(result[0]["risk_score"], 80)
        self.assertEqual(result[0]["risk_level"], "High")

    def test_score_does_not_exceed_100(self):

        dependencies = {
            "core": ["a", "b", "c"],
            "a": ["core", "b"],
            "b": ["core", "c"],
            "c": ["core", "a"]
        }

        impacted_files = [
            "core", "a", "b", "c"
        ]

        result = calculate_risk(
            impacted_files,
            dependencies
        )

        for item in result:
            self.assertLessEqual(item["risk_score"], 100)
            self.assertGreaterEqual(item["risk_score"], 0)

    def test_direct_impact_detection(self):

        dependencies = {
            "core": [],
            "main": ["core"],
            "dashboard": ["core"]
        }

        result = calculate_risk(
            ["core"],
            dependencies
        )

        self.assertEqual(
            result[0]["direct_dependents"], 2
        )

    def test_transitive_impact_detection(self):

        dependencies = {
            "core": [],
            "main": ["core"],
            "dashboard": ["main"]
        }

        result = calculate_risk(
            ["core"],
            dependencies
        )

        self.assertEqual(
            result[0]["transitive_dependents"], 1
        )


if __name__ == "__main__":
    unittest.main()
