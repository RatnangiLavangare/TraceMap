
import ast
import os
from collections import deque


def analyze_change_impact(project_path, changed_file):

    dependencies = {}

    for root, dirs, files in os.walk(project_path):

        dirs[:] = [
            d for d in dirs
            if d not in [".venv", "__pycache__", ".git"]
        ]

        for file in files:

            if not file.endswith(".py"):
                continue

            full_path = os.path.join(root, file)
            relative_path = os.path.relpath(
                full_path, project_path
            ).replace("\\", "/")

            module_name = relative_path[:-3].replace("/", ".")

            try:
                with open(full_path, "r", encoding="utf-8") as source:
                    tree = ast.parse(source.read())

                imports = []

                for node in ast.walk(tree):

                    if isinstance(node, ast.Import):
                        for item in node.names:
                            imports.append(item.name)

                    elif isinstance(node, ast.ImportFrom):
                        if node.module:
                            imports.append(node.module)

                dependencies[module_name] = imports

            except Exception:
                dependencies[module_name] = []

    reverse_dependencies = {
        module: [] for module in dependencies
    }

    for module, imports in dependencies.items():

        for imported in imports:

            for target in dependencies:

                if imported == target or imported.startswith(target + "."):
                    reverse_dependencies[target].append(module)

    changed_module = changed_file.replace("\\", "/")

    if changed_module.endswith(".py"):
        changed_module = changed_module[:-3]

    changed_module = changed_module.replace("/", ".")

    impacted = []
    visited = {changed_module}
    queue = deque([changed_module])

    while queue:

        current = queue.popleft()

        for dependent in reverse_dependencies.get(current, []):

            if dependent not in visited:
                visited.add(dependent)
                impacted.append(dependent)
                queue.append(dependent)

    return impacted
