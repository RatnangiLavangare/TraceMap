import os
import re
import pandas as pd


TOTAL_MUTANTS = 545


def load_mutation_results(project_path):

    report_path = os.path.join(
        project_path,
        "evaluation",
        "mutation_results.txt"
    )

    if not os.path.exists(report_path):
        return None

    with open(
        report_path,
        "r",
        encoding="utf-8"
    ) as file:
        report = file.read()

    counts = {
        "survived": 0,
        "timeout": 0,
        "no tests": 0
    }

    for line in report.splitlines():

        match = re.search(
            r":\s*(survived|timeout|no tests)\s*$",
            line.strip(),
            re.IGNORECASE
        )

        if match:
            status = match.group(1).lower()
            counts[status] += 1

    killed = (
        TOTAL_MUTANTS
        - counts["survived"]
        - counts["timeout"]
        - counts["no tests"]
    )

    denominator = (
        killed
        + counts["survived"]
        + counts["timeout"]
    )

    mutation_score = (
        killed / denominator * 100
        if denominator > 0
        else 0
    )

    return {
        "total_mutants": TOTAL_MUTANTS,
        "killed": killed,
        "survived": counts["survived"],
        "timeout": counts["timeout"],
        "no_tests": counts["no tests"],
        "mutation_score": round(mutation_score, 2)
    }


def show_mutation_dashboard(project_path):

    import streamlit as st

    st.header("Mutation Testing Evaluation")

    results = load_mutation_results(project_path)

    if results is None:
        st.warning("Mutation results file not found.")
        return

    st.subheader("Mutation Testing Summary")

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Mutants", results["total_mutants"])
    col2.metric("Killed Mutants", results["killed"])
    col3.metric(
        "Mutation Score",
        f'{results["mutation_score"]}%'
    )

    col4, col5, col6 = st.columns(3)

    col4.metric("Survived", results["survived"])
    col5.metric("Timeout", results["timeout"])
    col6.metric("No Tests", results["no_tests"])

    st.subheader("Mutation Status Distribution")

    chart_data = pd.DataFrame({
        "Status": ["Killed", "Survived", "Timeout", "No Tests"],
        "Count": [
            results["killed"],
            results["survived"],
            results["timeout"],
            results["no_tests"]
        ]
    })

    st.bar_chart(
        chart_data,
        x="Status",
        y="Count"
    )

    st.subheader("Mutation Score")

    st.progress(int(results["mutation_score"]))

    st.write(
        f'Mutation Score: {results["mutation_score"]}%'
    )

    st.caption(
        "Mutation Score = Killed / "
        "(Killed + Survived + Timeout) × 100. "
        "No-test mutants are excluded."
    )

    st.info(
        "Survived mutants indicate changes not detected "
        "by the test suite. Timeout and no-test mutants "
        "are reported separately."
    )