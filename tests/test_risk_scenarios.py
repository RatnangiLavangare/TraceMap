
import unittest

from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority


class TestRiskScenarios(unittest.TestCase):

    def test_low_risk_scenario(self):

        dependencies = {
            "core": [],
            "module_a": ["core"]
        }

        result = calculate_risk(["core"], dependencies)

        self.assertEqual(result[0]["risk_level"], "Low")

    def test_medium_risk_scenario(self):

        dependencies = {
            "core": ["module_a"],
            "module_a": ["core"],
            "module_b": ["core"],
            "module_c": ["core"],
            "module_d": ["core"],
            "module_e": ["core"],
            "module_f": ["core"]
        }

        result = calculate_risk(["core"], dependencies)

        self.assertEqual(result[0]["risk_level"], "Medium")

    def test_high_risk_scenario(self):

        dependencies = {
            "core": [
                "module_a", "module_b", "module_c",
                "module_d", "module_e", "module_f",
                "module_g", "module_h"
            ],
            "module_a": ["core"],
            "module_b": ["core"],
            "module_c": ["core"],
            "module_d": ["core"],
            "module_e": ["core"],
            "module_f": ["core"],
            "module_g": ["core"],
            "module_h": ["core"]
        }

        result = calculate_risk(["core"], dependencies)

        self.assertEqual(result[0]["risk_level"], "High")

    def test_high_risk_gets_p1_priority(self):

        risk_results = [
            {
                "file": "core",
                "risk_score": 85,
                "risk_level": "High"
            }
        ]

        priority = calculate_testing_priority(risk_results)

        self.assertEqual(
            priority[0]["priority"],
            "P1 - Test First"
        )


if __name__ == "__main__":
    unittest.main()
