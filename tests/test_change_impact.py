
import unittest
import tempfile
import os

from analyzer.change_impact import analyze_change_impact


class TestChangeImpact(unittest.TestCase):

    def test_detect_direct_impact(self):

        with tempfile.TemporaryDirectory() as project:

            with open(os.path.join(project, "scanner.py"), "w") as file:
                file.write("def scan():\n    pass\n")

            with open(os.path.join(project, "main.py"), "w") as file:
                file.write("from scanner import scan\n")

            result = analyze_change_impact(project, "scanner.py")

            self.assertIn("main", result)

    def test_no_impact_found(self):

        with tempfile.TemporaryDirectory() as project:

            with open(os.path.join(project, "helper.py"), "w") as file:
                file.write("def help_function():\n    pass\n")

            with open(os.path.join(project, "main.py"), "w") as file:
                file.write("print('Hello')\n")

            result = analyze_change_impact(project, "helper.py")

            self.assertEqual(result, [])

    def test_detect_transitive_impact(self):

        with tempfile.TemporaryDirectory() as project:

            with open(os.path.join(project, "a.py"), "w") as file:
                file.write("x = 10\n")

            with open(os.path.join(project, "b.py"), "w") as file:
                file.write("import a\n")

            with open(os.path.join(project, "c.py"), "w") as file:
                file.write("import b\n")

            result = analyze_change_impact(project, "a.py")

            self.assertIn("b", result)
            self.assertIn("c", result)


if __name__ == "__main__":
    unittest.main()
