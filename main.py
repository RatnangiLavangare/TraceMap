
import streamlit as st
import pandas as pd
import os

from analyzer.file_scanner import scan_python_file
from analyzer.dependency_analyzer import analyze_dependencies
from analyzer.change_impact import analyze_change_impact
from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority
from dashboard.graph_visualizer import create_dependency_graph


st.set_page_config(
    page_title="TraceMap",
    page_icon="🔍",
    layout="wide"
)

st.title("🔍 TraceMap")
st.subheader("Dynamic Software Change Impact and Risk Analysis")

st.write(
    "Analyze software changes, identify affected files "
    "and prioritize testing."
)

st.divider()

st.header("📊 Project Monitoring Dashboard")

st.info("Scan your project to begin analysis.")

st.divider()

st.header("📁 Project Analysis")

uploaded_file = st.file_uploader(
    "Upload a Python file",
    type=["py"]
)

if uploaded_file is not None:

    st.success(f"File uploaded: {uploaded_file.name}")

    result = scan_python_file(uploaded_file.getvalue())

    if result["status"] == "Success":

        st.subheader("File Scan Results")

        st.metric("Total Functions", result["total_functions"])
        st.metric("Total Imports", result["total_imports"])

        st.write("Functions Found:", result["functions"])
        st.write("Imports Found:", result["imports"])

    else:
        st.error(result["message"])


st.divider()

st.header("🔗 Dependency Analysis")

if st.button("Scan TraceMap Project"):

    project_path = os.getcwd()

    dependencies = analyze_dependencies(project_path)

    st.success("Project Scan Completed!")

    st.subheader("Python Files Found")

    for file_name in dependencies:
        st.write("📄", file_name)

    st.subheader("File Dependencies")

    for file_name, imports in dependencies.items():
        st.write(f"**{file_name}**")
        st.write("Imports:", imports)

    st.subheader("📊 Software Dependency Graph")

    graph_figure = create_dependency_graph(dependencies)

    if graph_figure:
        st.plotly_chart(
            graph_figure,
            use_container_width=True
        )
    else:
        st.info("No dependencies found to display.")


st.divider()

st.header("🔍 Change Impact Analysis")

project_path = os.getcwd()

python_files = []

for root, dirs, files in os.walk(project_path):

    dirs[:] = [
        d for d in dirs
        if d not in [".venv", "__pycache__", ".git"]
    ]

    for file in files:

        if file.endswith(".py"):

            full_path = os.path.join(root, file)

            relative_path = os.path.relpath(
                full_path, project_path
            ).replace("\\", "/")

            python_files.append(relative_path)


if python_files:

    changed_file = st.selectbox(
        "Select the file that has been changed:",
        python_files
    )

    if st.button("Analyze Change Impact"):

        impacted_files = analyze_change_impact(
            project_path,
            changed_file
        )

        st.subheader("Impact Analysis Results")

        if impacted_files:

            st.warning("Affected files found!")

            for file in impacted_files:
                st.write("⚠️", file)

            dependencies = analyze_dependencies(project_path)

            risk_results = calculate_risk(
                impacted_files,
                dependencies
            )

            st.subheader("⚠️ Risk Analysis")

            if risk_results:

                average_score = round(
                    sum(item["risk_score"] for item in risk_results)
                    / len(risk_results)
                )

                max_score = max(
                    item["risk_score"] for item in risk_results
                )

                if max_score >= 70:
                    overall_level = "High"
                elif max_score >= 40:
                    overall_level = "Medium"
                else:
                    overall_level = "Low"

                st.metric(
                    "Average Risk Score",
                    f"{average_score}/100"
                )

                st.metric(
                    "Overall Risk Level",
                    overall_level
                )

                st.metric(
                    "Total Impacted Files",
                    len(risk_results)
                )

                for item in risk_results:

                    st.write(
                        f"File: {item['file']} | "
                        f"Score: {item['risk_score']}/100 | "
                        f"Risk: {item['risk_level']}"
                    )

            priority_list = calculate_testing_priority(
                risk_results
            )

            st.subheader("🧪 Testing Priority")

            for item in priority_list:

                st.write("📌 File:", item["file"])
                st.write("Risk Score:", item["risk_score"])
                st.warning(item["priority"])

        else:
            st.success("No dependent files found.")

else:
    st.info("No Python files found in the project.")
