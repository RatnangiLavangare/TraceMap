
def calculate_risk(impacted_files, dependencies=None):

    total_impacted = len(impacted_files)

    total_dependencies = sum(
        len(imports)
        for imports in (dependencies or {}).values()
    )

    risk_results = []

    for file in impacted_files:

        impact_score = min(total_impacted * 10, 40)

        dependency_score = min(
            len((dependencies or {}).get(file, [])) * 10,
            30
        )

        centrality_score = min(
            total_dependencies * 2,
            30
        )

        risk_score = min(
            impact_score + dependency_score + centrality_score,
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
            "risk_level": risk_level
        })

    return risk_results
