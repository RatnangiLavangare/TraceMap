
import os
import unittest

from analyzer.change_impact import analyze_change_impact


PROJECT_PATH = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)


class TestSampleProject(unittest.TestCase):

    def test_tax_file_impact(self):

        impacted = analyze_change_impact(
            PROJECT_PATH,
            "sample_project/tax.py"
        )

        expected = {
            "sample_project.invoice",
            "sample_project.report",
            "sample_project.payment",
            "sample_project.notification",
            "sample_project.order",
            "sample_project.shipping",
            "sample_project.audit"
        }

        self.assertEqual(set(impacted), expected)

    def test_invoice_file_impact(self):

        impacted = analyze_change_impact(
            PROJECT_PATH,
            "sample_project/invoice.py"
        )

        expected = {
            "sample_project.report",
            "sample_project.payment",
            "sample_project.notification",
            "sample_project.order",
            "sample_project.shipping",
            "sample_project.audit"
        }

        self.assertEqual(set(impacted), expected)

    def test_report_file_impact(self):

        impacted = analyze_change_impact(
            PROJECT_PATH,
            "sample_project/report.py"
        )

        expected = {
            "sample_project.payment",
            "sample_project.notification"
        }

        self.assertEqual(set(impacted), expected)

    def test_independent_notification_file(self):

        impacted = analyze_change_impact(
            PROJECT_PATH,
            "sample_project/notification.py"
        )

        self.assertEqual(impacted, [])


if __name__ == "__main__":
    unittest.main()
