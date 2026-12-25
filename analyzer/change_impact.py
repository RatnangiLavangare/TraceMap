
import os
from collections import deque

from analyzer.dependency_analyzer import analyze_dependencies

def normalize_changed_module(changed_file, project_path):

    changed_file = os.path.normpath(changed_file)

    if os.path.isabs(changed_file):

        changed_file = os.path.relpath(
            changed_file,
            project_path
        )

    changed_file = changed_file.replace("\\", "/")

    if changed_file.endswith(".py"):
        changed_file = changed_file[:-3]

    changed_module = changed_file.replace("/", ".")

    if changed_module.endswith(".__init__"):
        changed_module = changed_module[:-9]

    return changed_module

def resolve_internal_dependency(imported, modules):

    matching_modules = [
        module
        for module in modules
        if (
            imported == module
            or imported.startswith(module + ".")
        )
    ]

    if not matching_modules:
        return None

    # Select the most specific matching module.
    return max(
        matching_modules,
        key=len
    )

def analyze_change_impact(project_path, changed_file):

    project_path = os.path.abspath(project_path)

    # Use the same dependency analyzer used by Risk Calculator.
    dependencies = analyze_dependencies(project_path)

    modules = set(dependencies.keys())

    changed_module = normalize_changed_module(
        changed_file,
        project_path
    )

    if changed_module not in modules:
        return []

    reverse_dependencies = {
        module: set()
        for module in modules
    }

    # Build reverse dependency graph.
    for module, imports in dependencies.items():

        for imported in imports:

            target = resolve_internal_dependency(
                imported,
                modules
            )

            if target and target != module:
                reverse_dependencies[target].add(module)

    # Find all direct and transitive impacted modules.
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