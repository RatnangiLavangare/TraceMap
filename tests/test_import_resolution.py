
import os
import tempfile
import unittest

from analyzer.dependency_analyzer import analyze_dependencies


class TestImportResolution(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()
        self.project_path = self.temp_dir.name

    def tearDown(self):

        self.temp_dir.cleanup()

    def create_file(self, relative_path, content):

        file_path = os.path.join(
            self.project_path,
            relative_path
        )

        os.makedirs(
            os.path.dirname(file_path),
            exist_ok=True
        )

        with open(
            file_path,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(content)

    def test_absolute_import(self):

        self.create_file(
            "main.py",
            "import package.utils\n"
        )

        self.create_file(
            "package/utils.py",
            "def helper():\n"
            "    pass\n"
        )

        result = analyze_dependencies(
            self.project_path
        )

        self.assertIn(
            "package.utils",
            result["main"]
        )

    def test_from_import(self):

        self.create_file(
            "main.py",
            "from package import utils\n"
        )

        self.create_file(
            "package/utils.py",
            "def helper():\n"
            "    pass\n"
        )

        result = analyze_dependencies(
            self.project_path
        )

        self.assertIn(
            "package",
            result["main"]
        )

        self.assertIn(
            "package.utils",
            result["main"]
        )

    def test_relative_import(self):

        self.create_file(
            "package/__init__.py",
            ""
        )

        self.create_file(
            "package/main.py",
            "from . import utils\n"
        )

        self.create_file(
            "package/utils.py",
            "def helper():\n"
            "    pass\n"
        )

        result = analyze_dependencies(
            self.project_path
        )

        self.assertIn(
            "package.utils",
            result["package.main"]
        )

    def test_duplicate_imports(self):

        self.create_file(
            "main.py",
            "import os\n"
            "import os\n"
        )

        result = analyze_dependencies(
            self.project_path
        )

        self.assertEqual(
            result["main"].count("os"),
            1
        )

    def test_excluded_directory(self):

        self.create_file(
            ".venv/hidden.py",
            "import os\n"
        )

        self.create_file(
            "main.py",
            "import os\n"
        )

        result = analyze_dependencies(
            self.project_path
        )

        self.assertNotIn(
            ".venv.hidden",
            result
        )

    def test_invalid_python_file(self):

        self.create_file(
            "invalid.py",
            "def broken(\n"
        )

        result = analyze_dependencies(
            self.project_path
        )

        self.assertIn(
            "invalid",
            result
        )

        self.assertEqual(
            result["invalid"],
            []
        )


if __name__ == "__main__":
    unittest.main()
