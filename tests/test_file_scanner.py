
import unittest

from analyzer.file_scanner import scan_python_file


class TestFileScanner(unittest.TestCase):

    def test_detect_functions(self):

        code = b"""
def calculate():
    return 10

def display():
    print("Hello")
"""

        result = scan_python_file(code)

        self.assertEqual(result["status"], "Success")
        self.assertEqual(result["total_functions"], 2)

    def test_detect_imports(self):

        code = b"""
import os
import json
from pathlib import Path
"""

        result = scan_python_file(code)

        self.assertEqual(result["status"], "Success")
        self.assertGreaterEqual(result["total_imports"], 3)

    def test_invalid_python_code(self):

        code = b"""
def broken(
    print("Error")
"""

        result = scan_python_file(code)

        self.assertEqual(result["status"], "Error")

    def test_empty_file(self):

        result = scan_python_file(b"")

        self.assertEqual(result["status"], "Success")
        self.assertEqual(result["total_functions"], 0)
        self.assertEqual(result["total_imports"], 0)


if __name__ == "__main__":
    unittest.main()
