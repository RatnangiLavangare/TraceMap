
import unittest
import tempfile
import os

from analyzer.dependency_analyzer import analyze_dependencies


class TestDependencyAnalyzer(unittest.TestCase):

    def test_detect_python_files(self):

        with tempfile.TemporaryDirectory() as project:

            file_path = os.path.join(project, "main.py")

            with open(file_path, "w", encoding="utf-8") as file:
                file.write("import os\n")

            result = analyze_dependencies(project)

            self.assertIn("main", result)

    def test_detect_imports(self):

        with tempfile.TemporaryDirectory() as project:

            file_path = os.path.join(project, "app.py")

            with open(file_path, "w", encoding="utf-8") as file:
                file.write(
                    "import os\n"
                    "import json\n"
                    "from pathlib import Path\n"
                )

            result = analyze_dependencies(project)

            self.assertIn("os", result["app"])
            self.assertIn("json", result["app"])
            self.assertIn("pathlib", result["app"])

    def test_ignore_non_python_files(self):

        with tempfile.TemporaryDirectory() as project:

            file_path = os.path.join(project, "notes.txt")

            with open(file_path, "w", encoding="utf-8") as file:
                file.write("This is a text file")

            result = analyze_dependencies(project)

            self.assertEqual(result, {})


if __name__ == "__main__":
    unittest.main()
