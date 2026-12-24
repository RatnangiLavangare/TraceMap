
import unittest

from core.testing_priority import calculate_testing_priority


class TestTestingPriority(unittest.TestCase):

    def test_high_risk_priority(self):

        risk_results = [
            {
                "file": "main.py",
                "risk_score": 80,
                "risk_level": "High"
            }
        ]

        result = calculate_testing_priority(risk_results)

        self.assertEqual(
            result[0]["priority"],
            "P1 - Test First"
        )

    def test_medium_risk_priority(self):

        risk_results = [
            {
                "file": "scanner.py",
                "risk_score": 50,
                "risk_level": "Medium"
            }
        ]

        result = calculate_testing_priority(risk_results)

        self.assertEqual(
            result[0]["priority"],
            "P2 - Test Soon"
        )

    def test_low_risk_priority(self):

        risk_results = [
            {
                "file": "helper.py",
                "risk_score": 20,
                "risk_level": "Low"
            }
        ]

        result = calculate_testing_priority(risk_results)

        self.assertEqual(
            result[0]["priority"],
            "P3 - Normal Testing"
        )

    def test_empty_risk_results(self):

        result = calculate_testing_priority([])

        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
