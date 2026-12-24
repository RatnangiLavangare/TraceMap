def calculate_testing_priority(risk_results):

    priority_list = []

    for result in risk_results:
        risk_score = result["risk_score"]

        if risk_score >= 70:
            priority = "P1 - Test First"

        elif risk_score >= 40:
            priority = "P2 - Test Soon"

        else:
            priority = "P3 - Normal Testing"

        priority_list.append({
            "file": result["file"],
            "risk_score": risk_score,
            "priority": priority
        })

    return priority_list