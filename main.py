
import streamlit as st
import os
import pandas as pd

from analyzer.file_scanner import scan_python_file
from analyzer.dependency_analyzer import analyze_dependencies
from analyzer.change_impact import analyze_change_impact
from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority
from dashboard.graph_visualizer import create_dependency_graph
from dashboard.research_dashboard import show_research_dashboard

from evaluation.real_world_evaluation import show_real_world_evaluation
from evaluation.test_selection_dashboard import show_test_selection_dashboard
from evaluation.mutation_evaluation import show_mutation_dashboard


st.set_page_config(
    page_title="TraceMap",
    page_icon="🔍",
    layout="wide"
)

# APPLICATION HEADER

st.title("🔍 TraceMap")

st.subheader(
    "Dynamic Software Change Impact and Risk Analysis"
)

st.write(
    "Analyze software changes, identify affected files "
    "and prioritize testing."
)

st.divider()

# PROJECT MONITORING DASHBOARD

st.header("📊 Project Monitoring Dashboard")

project_path = os.getcwd()

all_python_files = []

for root, dirs, files in os.walk(project_path):

    dirs[:] = [
        folder
        for folder in dirs
        if folder not in [
            ".venv",
            "__pycache__",
            ".git",
            ".pytest_cache"
        ]
    ]

    for file in files:

        if file.endswith(".py"):

            relative_path = os.path.relpath(
                os.path.join(root, file),
                project_path
            ).replace("\\", "/")

            all_python_files.append(relative_path)

all_python_files.sort()

total_files = len(all_python_files)

total_folders = len([
    folder
    for folder in os.listdir(project_path)
    if os.path.isdir(os.path.join(project_path, folder))
    and folder not in [
        ".venv",
        ".git",
        "__pycache__",
        ".pytest_cache"
    ]
])

col1, col2, col3 = st.columns(3)

col1.metric("Total Python Files", total_files)
col2.metric("Total Project Folders", total_folders)
col3.metric("Project Status", "Ready")

st.info(
    "TraceMap is ready to analyze software changes "
    "and monitor project dependencies."
)

st.divider()

# FILE SCANNER

st.header("📁 Project Analysis")

uploaded_file = st.file_uploader(
    "Upload a Python file",
    type=["py"]
)

if uploaded_file is not None:

    st.success(
        f"File uploaded: {uploaded_file.name}"
    )

    result = scan_python_file(
        uploaded_file.getvalue()
    )

    if result["status"] == "Success":

        st.subheader("File Scan Results")

        col1, col2 = st.columns(2)

        col1.metric(
            "Total Functions",
            result["total_functions"]
        )

        col2.metric(
            "Total Imports",
            result["total_imports"]
        )

        st.write(
            "Functions Found:",
            result["functions"]
        )

        st.write(
            "Imports Found:",
            result["imports"]
        )

    else:

        st.error(result["message"])

st.divider()

# DEPENDENCY ANALYSIS

st.header("🔗 Dependency Analysis")

if st.button("Scan TraceMap Project"):

    dependencies = analyze_dependencies(
        project_path
    )

    st.success("Project Scan Completed!")

    total_dependencies = sum(
        len(imports)
        for imports in dependencies.values()
    )

    st.metric(
        "Total Dependencies",
        total_dependencies
    )

    st.subheader("Python Files Found")

    for file_name in dependencies:
        st.write("📄", file_name)

    st.subheader("File Dependencies")

    for file_name, imports in dependencies.items():

        st.write(f"**{file_name}**")
        st.write("Imports:", imports)

    st.subheader("📊 Software Dependency Graph")

    graph_figure = create_dependency_graph(
        dependencies
    )

    if graph_figure:

        st.plotly_chart(
            graph_figure,
            use_container_width=True
        )

    else:

        st.info("No dependencies found to display.")

st.divider()

# CHANGE IMPACT ANALYSIS

st.header("🔍 Change Impact Analysis")

if all_python_files:

    changed_file = st.selectbox(
        "Select the file that has been changed:",
        all_python_files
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

            dependencies = analyze_dependencies(
                project_path
            )

            risk_results = calculate_risk(
                impacted_files,
                dependencies
            )

            st.subheader(
                "📊 Risk-Based Dependency Graph"
            )

            risk_graph = create_dependency_graph(
                dependencies,
                risk_results=risk_results
            )

            if risk_graph:

                st.plotly_chart(
                    risk_graph,
                    use_container_width=True
                )

            st.subheader("⚠️ Risk Analysis")

            if risk_results:

                average_score = round(
                    sum(
                        item["risk_score"]
                        for item in risk_results
                    ) / len(risk_results)
                )

                max_score = max(
                    item["risk_score"]
                    for item in risk_results
                )

                if max_score >= 70:
                    overall_level = "High"

                elif max_score >= 40:
                    overall_level = "Medium"

                else:
                    overall_level = "Low"

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Average Risk Score",
                    f"{average_score}/100"
                )

                col2.metric(
                    "Overall Risk Level",
                    overall_level
                )

                col3.metric(
                    "Total Impacted Files",
                    len(risk_results)
                )

                st.subheader(
                    "📈 Risk Score Breakdown"
                )

                for item in risk_results:

                    st.write(
                        f"**File: {item['file']}**"
                    )

                    st.metric(
                        "Final Risk Score",
                        f"{item['risk_score']}/100"
                    )

                    st.write(
                        f"Risk Level: {item['risk_level']}"
                    )

                    st.write("**Impact Analysis**")

                    st.write(
                        f"Direct Impact Score: "
                        f"{item['direct_impact_score']}/20"
                    )

                    st.write(
                        f"Transitive Impact Score: "
                        f"{item['transitive_impact_score']}/20"
                    )

                    st.write(
                        f"Total Impact Score: "
                        f"{item['impact_score']}/40"
                    )

                    st.write("**Dependency Analysis**")

                    st.write(
                        f"Dependency Coupling Score: "
                        f"{item['dependency_score']}/30"
                    )

                    st.write(
                        f"Dependency Count: "
                        f"{item['dependency_count']}"
                    )

                    st.write("**Network Analysis**")

                    st.write(
                        f"Centrality Score: "
                        f"{item['centrality_score']}/30"
                    )

                    st.write(
                        f"Degree Centrality: "
                        f"{item['degree_centrality']}"
                    )

                    st.write(
                        f"Direct Dependents: "
                        f"{item['direct_dependents']}"
                    )

                    st.write(
                        f"Transitive Dependents: "
                        f"{item['transitive_dependents']}"
                    )

                    st.divider()

                priority_list = calculate_testing_priority(
                    risk_results
                )

                st.subheader("🧪 Testing Priority")

                for item in priority_list:

                    st.write(
                        "📌 File:",
                        item["file"]
                    )

                    st.write(
                        "Risk Score:",
                        item["risk_score"]
                    )

                    st.warning(item["priority"])

                st.divider()

                show_research_dashboard(
                    risk_results,
                    priority_list
                )

        else:

            st.success("No dependent files found.")

else:

    st.info("No Python files found in the project.")

# SCALABILITY EVALUATION DASHBOARD

st.divider()

st.header("📈 Scalability Evaluation")

st.write(
    "Analyze TraceMap execution time "
    "with increasing project size."
)

evaluation_dir = os.path.join(
    project_path,
    "evaluation"
)

csv_path = os.path.join(
    evaluation_dir,
    "scalability_results.csv"
)

graph_path = os.path.join(
    evaluation_dir,
    "scalability_graph.png"
)

if os.path.exists(csv_path):

    try:

        scalability_df = pd.read_csv(csv_path)

        st.subheader("Project Scalability Results")

        st.dataframe(
            scalability_df,
            use_container_width=True,
            hide_index=True
        )

        if (
            "Project Size" in scalability_df.columns
            and "Average Execution Time" in scalability_df.columns
        ):

            st.subheader(
                "Execution Time vs Project Size"
            )

            st.line_chart(
                scalability_df,
                x="Project Size",
                y="Average Execution Time"
            )

        if os.path.exists(graph_path):

            st.subheader(
                "Scalability Evaluation Graph"
            )

            st.image(
                graph_path,
                use_container_width=True
            )

        st.success(
            "Actual scalability evaluation results loaded successfully."
        )

    except Exception as error:

        st.error(
            f"Unable to load scalability results: {error}"
        )

else:

    st.warning(
        "Scalability results not found. "
        "Run the scalability evaluation script first."
    )

# REAL-WORLD EVALUATION DASHBOARD

st.divider()

show_real_world_evaluation()

# TEST SELECTION RESEARCH DASHBOARD

st.divider()

show_test_selection_dashboard()

# MUTATION TESTING EVALUATION DASHBOARD

st.divider()

show_mutation_dashboard(project_path)

# APPLICATION FOOTER

st.divider()

st.caption(
    "TraceMap | Dynamic Software Change Impact "
    "and Risk Analysis System"
)
