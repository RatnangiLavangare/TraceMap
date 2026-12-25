
from collections import deque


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


def calculate_risk(impacted_files, dependencies=None):

    dependencies = dependencies or {}

    modules = set(dependencies.keys())

    # Build dependency graph.
    graph = {
        module: set()
        for module in modules
    }

    reverse_graph = {
        module: set()
        for module in modules
    }

    for module, imports in dependencies.items():

        for imported in imports:

            target = resolve_internal_dependency(
                imported,
                modules
            )

            if target and target != module:

                graph[module].add(target)
                reverse_graph[target].add(module)

    risk_results = []

    total_modules = len(modules)

    for file in impacted_files:

        if file not in modules:
            continue

        # Direct impact.
        direct_dependents = reverse_graph.get(
            file,
            set()
        )

        direct_count = len(direct_dependents)

        direct_impact_score = min(
            direct_count * 10,
            20
        )

        # Transitive impact using BFS.
        visited = set(direct_dependents)
        queue = deque(direct_dependents)

        while queue:

            current = queue.popleft()

            for dependent in reverse_graph.get(
                current,
                set()
            ):

                if (
                    dependent != file
                    and dependent not in visited
                ):

                    visited.add(dependent)
                    queue.append(dependent)

        transitive_count = len(
            visited - direct_dependents
        )

        transitive_impact_score = min(
            transitive_count * 5,
            20
        )

        impact_score = (
            direct_impact_score
            + transitive_impact_score
        )

        # Dependency coupling.
        dependency_count = len(
            graph.get(file, set())
        )

        dependency_score = min(
            dependency_count * 5,
            30
        )

        # Degree centrality.
        connected_count = (
            len(graph.get(file, set()))
            + len(reverse_graph.get(file, set()))
        )

        if total_modules > 1:

            centrality = connected_count / (
                2 * (total_modules - 1)
            )

        else:
            centrality = 0

        centrality_score = round(
            centrality * 30
        )

        # Final risk score.
        risk_score = min(
            impact_score
            + dependency_score
            + centrality_score,
            100
        )

        if risk_score >= 70:
            risk_level = "High"

        elif risk_score >= 40:
            risk_level = "Medium"

        else:
            risk_level = "Low"

        risk_results.append({

            "file": file,

            "risk_score": risk_score,

            "risk_level": risk_level,

            "impact_score": impact_score,

            "direct_impact_score": direct_impact_score,

            "transitive_impact_score": transitive_impact_score,

            "dependency_score": dependency_score,

            "centrality_score": centrality_score,

            "direct_dependents": direct_count,

            "transitive_dependents": transitive_count,

            "dependency_count": dependency_count,

            "degree_centrality": round(
                centrality,
                3
            )

        })

    return risk_results
