
import ast
import os


EXCLUDED_DIRS = {
    ".venv",
    "__pycache__",
    ".git",
    ".pytest_cache"
}


def analyze_dependencies(project_path):

    dependencies = {}

    for root, dirs, files in os.walk(project_path):

        dirs[:] = [
            folder for folder in dirs
            if folder not in EXCLUDED_DIRS
        ]

        for file in files:

            if not file.endswith(".py"):
                continue

            file_path = os.path.join(root, file)

            relative_path = os.path.relpath(
                file_path, project_path
            ).replace("\\", "/")

            module_name = relative_path[:-3].replace("/", ".")

            if module_name.endswith(".__init__"):
                module_name = module_name[:-9]

            imports = []

            try:

                with open(
                    file_path, "r", encoding="utf-8"
                ) as source:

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
                imports = []

            dependencies[module_name] = imports

    return dependencies
