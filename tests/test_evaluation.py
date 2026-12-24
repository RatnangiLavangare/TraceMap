import unittest
import os

from analyzer.change_impact import analyze_change_impact


PROJECT_PATH = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)


def calculate_metrics(expected, predicted):

    expected = set(expected)
    predicted = set(predicted)

    true_positive = len(expected & predicted)
    false_positive = len(predicted - expected)
    false_negative = len(expected - predicted)

    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive else 0
    )

    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative else 0
    )

    f1_score = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1_score": round(f1_score, 3)
    }


class TestEvaluationMetrics(unittest.TestCase):

    def test_perfect_prediction(self):

        result = calculate_metrics(
            ["A", "B", "C"],
            ["A", "B", "C"]
        )

        self.assertEqual(result["precision"], 1.0)
        self.assertEqual(result["recall"], 1.0)
        self.assertEqual(result["f1_score"], 1.0)

    def test_partial_prediction(self):

        result = calculate_metrics(
            ["A", "B", "C"],
            ["A", "B", "D"]
        )

        self.assertEqual(result["precision"], 0.667)
        self.assertEqual(result["recall"], 0.667)
        self.assertEqual(result["f1_score"], 0.667)

    def test_empty_prediction(self):

        result = calculate_metrics(
            ["A", "B"],
            []
        )

        self.assertEqual(result["precision"], 0)
        self.assertEqual(result["recall"], 0)
        self.assertEqual(result["f1_score"], 0)

    def test_actual_tracemap_evaluation(self):

        expected = {
            "sample_project.invoice",
            "sample_project.report",
            "sample_project.payment",
            "sample_project.notification",
            "sample_project.order",
            "sample_project.shipping",
            "sample_project.audit"
        }

        predicted = analyze_change_impact(
            PROJECT_PATH,
            "sample_project/tax.py"
        )

        result = calculate_metrics(
            expected,
            predicted
        )

        print("\nTraceMap Evaluation Results:")
        print("Precision:", result["precision"])
        print("Recall:", result["recall"])
        print("F1-Score:", result["f1_score"])

        self.assertEqual(result["precision"], 1.0)
        self.assertEqual(result["recall"], 1.0)
        self.assertEqual(result["f1_score"], 1.0)


if __name__ == "__main__":
    unittest.main()