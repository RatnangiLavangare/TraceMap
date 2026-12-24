
import unittest

from risk_engine.risk_calculator import calculate_risk


class TestRiskCalculator(unittest.TestCase):

    def test_empty_impacted_files(self):

        result = calculate_risk([], {})

        self.assertEqual(result, [])

    def test_risk_score_calculation(self):

        impacted_files = ["main.py"]

        dependencies = {
            "main.py": ["file1", "file2"]
        }

        result = calculate_risk(
            impacted_files,
            dependencies
        )

        self.assertEqual(result[0]["risk_score"], 34)
        self.assertEqual(result[0]["risk_level"], "Low")

    def test_high_risk_level(self):

        impacted_files = ["file1", "file2", "file3", "file4"]

        dependencies = {
            "file1": ["a", "b", "c"],
            "file2": ["a", "b", "c"],
            "file3": ["a", "b", "c"],
            "file4": ["a", "b", "c"]
        }

        result = calculate_risk(
            impacted_files,
            dependencies
        )

        self.assertEqual(result[0]["risk_level"], "High")

    def test_score_does_not_exceed_100(self):

        impacted_files = ["file1", "file2", "file3", "file4", "file5"]

        dependencies = {
            file: ["a", "b", "c", "d", "e"]
            for file in impacted_files
        }

        result = calculate_risk(
            impacted_files,
            dependencies
        )

        for item in result:
            self.assertLessEqual(item["risk_score"], 100)


if __name__ == "__main__":
    unittest.main()
