
import ast
import os
from collections import deque


EXCLUDED_DIRS = {
    ".venv",
    "__pycache__",
    ".git",
    ".pytest_cache"
}


def get_python_files(project_path):

    python_files = {}

    for root, dirs, files in os.walk(project_path):

        dirs[:] = [
            folder for folder in dirs
            if folder not in EXCLUDED_DIRS
        ]

        for file in files:

            if not file.endswith(".py"):
                continue

            full_path = os.path.join(root, file)

            relative_path = os.path.relpath(
                full_path, project_path
            ).replace("\\", "/")

            module_name = relative_path[:-3].replace("/", ".")

            if module_name.endswith(".__init__"):
                module_name = module_name[:-9]

            python_files[module_name] = full_path

    return python_files


def extract_imports(file_path, module_name):

    imports = []

    try:
        with open(file_path, "r", encoding="utf-8") as source:
            tree = ast.parse(source.read())

        for node in ast.walk(tree):

            if isinstance(node, ast.Import):

                for item in node.names:
                    imports.append(item.name)

            elif isinstance(node, ast.ImportFrom):

                imported_module = node.module or ""

                if node.level > 0:

                    package_parts = module_name.split(".")[:-1]

                    if node.level > 1:
                        package_parts = package_parts[
                            :-(node.level - 1)
                        ]

                    if imported_module:
                        package_parts.extend(
                            imported_module.split(".")
                        )

                    imported_module = ".".join(package_parts)

                if imported_module:
                    imports.append(imported_module)

                for item in node.names:

                    if item.name != "*":
                        if imported_module:
                            imports.append(
                                imported_module + "." + item.name
                            )

    except (SyntaxError, UnicodeDecodeError, OSError):
        pass

    return imports


def analyze_change_impact(project_path, changed_file):

    python_files = get_python_files(project_path)

    dependencies = {}

    for module_name, file_path in python_files.items():

        dependencies[module_name] = extract_imports(
            file_path,
            module_name
        )

    reverse_dependencies = {
        module: set()
        for module in dependencies
    }

    for module, imports in dependencies.items():

        for imported in imports:

            for target in dependencies:

                if (
                    imported == target
                    or imported.startswith(target + ".")
                    or target.startswith(imported + ".")
                ):

                    reverse_dependencies[target].add(module)

    changed_module = changed_file.replace("\\", "/")

    if changed_module.endswith(".py"):
        changed_module = changed_module[:-3]

    changed_module = changed_module.replace("/", ".")

    if changed_module.endswith(".__init__"):
        changed_module = changed_module[:-9]

    impacted = []
    visited = {changed_module}
    queue = deque([changed_module])

    while queue:

        current = queue.popleft()

        for dependent in sorted(
            reverse_dependencies.get(current, set())
        ):

            if dependent not in visited:

                visited.add(dependent)
                impacted.append(dependent)
                queue.append(dependent)

    return impacted
