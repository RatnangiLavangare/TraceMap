
import unittest

from core.testing_priority import calculate_testing_priority


class TestPriorityEvaluation(unittest.TestCase):

    def test_high_risk_file_gets_p1(self):

        risk_results = [
            {
                "file": "core.py",
                "risk_score": 85
            }
        ]

        result = calculate_testing_priority(risk_results)

        self.assertEqual(
            result[0]["priority"],
            "P1 - Test First"
        )

    def test_medium_risk_file_gets_p2(self):

        risk_results = [
            {
                "file": "dashboard.py",
                "risk_score": 55
            }
        ]

        result = calculate_testing_priority(risk_results)

        self.assertEqual(
            result[0]["priority"],
            "P2 - Test Soon"
        )

    def test_low_risk_file_gets_p3(self):

        risk_results = [
            {
                "file": "helper.py",
                "risk_score": 20
            }
        ]

        result = calculate_testing_priority(risk_results)

        self.assertEqual(
            result[0]["priority"],
            "P3 - Normal Testing"
        )

    
    def test_priority_order(self):

        risk_results = [
            {"file": "low.py", "risk_score": 20},
            {"file": "high.py", "risk_score": 90},
            {"file": "medium.py", "risk_score": 50}
        ]

        result = calculate_testing_priority(risk_results)

        priorities = [
            item["priority"]
            for item in result
        ]

        self.assertEqual(
            priorities,
            [
                "P1 - Test First",
                "P2 - Test Soon",
                "P3 - Normal Testing"
            ]
        )

        

if __name__ == "__main__":
    unittest.main()
