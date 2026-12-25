
import ast
import os


EXCLUDED_DIRS = {
    ".venv",
    "__pycache__",
    ".git",
    ".pytest_cache",
    "venv",
    "env"
}


def get_module_name(file_path, project_path):

    relative_path = os.path.relpath(
        file_path,
        project_path
    ).replace("\\", "/")

    module_name = relative_path[:-3].replace("/", ".")

    if module_name.endswith(".__init__"):
        module_name = module_name[:-9]

    return module_name


def resolve_relative_import(
    module_name,
    level,
    imported_module,
    is_init_file=False
):

    if is_init_file:
        package_parts = module_name.split(".")
    else:
        package_parts = module_name.split(".")[:-1]

    if level > 1:
        package_parts = package_parts[:-(level - 1)]

    if imported_module:
        package_parts.extend(imported_module.split("."))

    return ".".join(package_parts)


def extract_imports(file_path, module_name):

    imports = []

    is_init_file = (
        os.path.basename(file_path) == "__init__.py"
    )

    try:

        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as source:

            tree = ast.parse(source.read())

        for node in ast.walk(tree):

            if isinstance(node, ast.Import):

                for item in node.names:

                    if item.name not in imports:
                        imports.append(item.name)

            elif isinstance(node, ast.ImportFrom):

                imported_module = node.module or ""

                if node.level > 0:

                    imported_module = resolve_relative_import(
                        module_name,
                        node.level,
                        imported_module,
                        is_init_file
                    )

                # Add the base package/module.
                if imported_module:

                    if imported_module not in imports:
                        imports.append(imported_module)

                # Also add possible imported submodules.
                for item in node.names:

                    if item.name == "*":
                        continue

                    if imported_module:

                        full_import = (
                            imported_module + "." + item.name
                        )

                    else:
                        full_import = item.name

                    if full_import not in imports:
                        imports.append(full_import)

    except (SyntaxError, UnicodeDecodeError, OSError):
        return []

    return imports


def analyze_dependencies(project_path):

    dependencies = {}

    project_path = os.path.abspath(project_path)

    for root, dirs, files in os.walk(project_path):

        dirs[:] = sorted([
            folder
            for folder in dirs
            if folder not in EXCLUDED_DIRS
        ])

        for file in sorted(files):

            if not file.endswith(".py"):
                continue

            file_path = os.path.join(root, file)

            module_name = get_module_name(
                file_path,
                project_path
            )

            imports = extract_imports(
                file_path,
                module_name
            )

            dependencies[module_name] = imports

    return dependencies
