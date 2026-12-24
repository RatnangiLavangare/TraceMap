
import ast
import os


def analyze_dependencies(project_path):

    dependencies = {}

    for root, dirs, files in os.walk(project_path):

        dirs[:] = [d for d in dirs if d not in [".venv", "__pycache__", ".git"]]

        for file in files:

            if file.endswith(".py"):

                file_path = os.path.join(root, file)
                imports = []

                try:
                    with open(file_path, "r", encoding="utf-8") as source:
                        tree = ast.parse(source.read())

                    for node in ast.walk(tree):

                        if isinstance(node, ast.Import):
                            for item in node.names:
                                imports.append(item.name)

                        elif isinstance(node, ast.ImportFrom):
                            if node.module:
                                imports.append(node.module)

                    dependencies[file] = imports

                except Exception:
                    dependencies[file] = []

    return dependencies
