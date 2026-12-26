
import streamlit as st
import os
import io
import tempfile
import zipfile
import shutil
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


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

EXCLUDED_DIRS = {
    ".venv",
    "__pycache__",
    ".git",
    ".pytest_cache",
    "venv",
    "env",
    "node_modules"
}


def get_python_files(project_folder):

    python_files = []

    for root, dirs, files in os.walk(project_folder):

        dirs[:] = [
            folder
            for folder in dirs
            if folder not in EXCLUDED_DIRS
        ]

        for file in files:

            if file.endswith(".py"):

                file_path = os.path.join(root, file)

                relative_path = os.path.relpath(
                    file_path,
                    project_folder
                ).replace("\\", "/")

                python_files.append(relative_path)

    return sorted(python_files)


def extract_uploaded_project(uploaded_file):

    temp_folder = tempfile.mkdtemp(
        prefix="tracemap_upload_"
    )

    try:

        file_name = uploaded_file.name.lower()

        # ------------------------------------------
        # SINGLE PYTHON FILE
        # ------------------------------------------

        if file_name.endswith(".py"):

            safe_name = os.path.basename(
                uploaded_file.name
            )

            file_path = os.path.join(
                temp_folder,
                safe_name
            )

            with open(file_path, "wb") as file:

                file.write(
                    uploaded_file.getvalue()
                )

            return temp_folder, 1

        # ------------------------------------------
        # ZIP PROJECT
        # ------------------------------------------

        elif file_name.endswith(".zip"):

            zip_data = uploaded_file.getvalue()

            extracted_size = 0
            python_file_count = 0

            with zipfile.ZipFile(
                io.BytesIO(zip_data),
                "r"
            ) as zip_ref:

                members = zip_ref.infolist()

                file_members = [
                    member
                    for member in members
                    if not member.is_dir()
                ]

                if not file_members:

                    raise ValueError(
                        "The ZIP file is empty."
                    )

                # ----------------------------------
                # DETECT COMMON ROOT FOLDER
                # ----------------------------------

                first_parts = []

                has_root_level_file = False

                for member in file_members:

                    normalized_name = member.filename.replace(
                        "\\", "/"
                    )

                    parts = normalized_name.split("/")

                    if len(parts) == 1:
                        has_root_level_file = True

                    first_parts.append(parts[0])

                common_root = None

                if (
                    len(set(first_parts)) == 1
                    and not has_root_level_file
                ):

                    common_root = first_parts[0]

                # ----------------------------------
                # VALIDATE AND EXTRACT FILES
                # ----------------------------------

                for member in file_members:

                    normalized_name = member.filename.replace(
                        "\\", "/"
                    )

                    parts = normalized_name.split("/")

                    if (
                        normalized_name.startswith("/")
                        or ".." in parts
                        or (parts and ":" in parts[0])
                    ):

                        raise ValueError(
                            "ZIP contains an unsafe file path."
                        )

                    file_mode = (
                        member.external_attr >> 16
                    ) & 0o170000

                    if file_mode == 0o120000:

                        raise ValueError(
                            "ZIP contains a symbolic link."
                        )

                    extracted_size += member.file_size

                    if extracted_size > 500 * 1024 * 1024:

                        raise ValueError(
                            "Extracted project exceeds 500 MB."
                        )

                    if member.file_size > 200 * 1024 * 1024:

                        raise ValueError(
                            "A file inside ZIP exceeds 200 MB."
                        )

                    # Remove the common extra root folder.
                    if common_root:

                        if parts[0] != common_root:
                            raise ValueError(
                                "Invalid ZIP project structure."
                            )

                        parts = parts[1:]

                    if not parts:
                        continue

                    relative_path = os.path.join(*parts)

                    destination = os.path.realpath(
                        os.path.join(
                            temp_folder,
                            relative_path
                        )
                    )

                    if os.path.commonpath([
                        os.path.realpath(temp_folder),
                        destination
                    ]) != os.path.realpath(temp_folder):

                        raise ValueError(
                            "ZIP contains an unsafe file path."
                        )

                    os.makedirs(
                        os.path.dirname(destination),
                        exist_ok=True
                    )

                    with zip_ref.open(member) as source:

                        with open(destination, "wb") as target:

                            shutil.copyfileobj(
                                source,
                                target
                            )

                    if relative_path.lower().endswith(".py"):

                        python_file_count += 1

                if python_file_count == 0:

                    raise ValueError(
                        "No Python files found inside ZIP."
                    )

            return temp_folder, python_file_count

        else:

            raise ValueError(
                "Only .py and .zip files are supported."
            )

    except Exception:

        shutil.rmtree(
            temp_folder,
            ignore_errors=True
        )

        raise


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="TraceMap",
    page_icon="🔍",
    layout="wide"
)


# --------------------------------------------------
# APPLICATION HEADER
# --------------------------------------------------

st.title("🔍 TraceMap")

st.subheader(
    "Dynamic Software Change Impact and Risk Analysis"
)

st.write(
    "Analyze software changes, identify affected files "
    "and prioritize testing."
)

st.divider()


# --------------------------------------------------
# PROJECT MONITORING DASHBOARD
# --------------------------------------------------

st.header("📊 Project Monitoring Dashboard")

project_path = os.getcwd()

all_python_files = get_python_files(
    project_path
)

total_files = len(all_python_files)

total_folders = len([
    folder
    for folder in os.listdir(project_path)
    if os.path.isdir(
        os.path.join(project_path, folder)
    )
    and folder not in EXCLUDED_DIRS
])

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Python Files",
    total_files
)

col2.metric(
    "Total Project Folders",
    total_folders
)

col3.metric(
    "Project Status",
    "Ready"
)

st.info(
    "TraceMap is ready to analyze software changes "
    "and monitor project dependencies."
)

st.divider()


# --------------------------------------------------
# PROJECT ANALYSIS - FILE UPLOAD
# --------------------------------------------------

st.header("📁 Project Analysis")

st.write(
    "Upload a single Python file or a ZIP file "
    "containing your complete Python project."
)

uploaded_file = st.file_uploader(
    "Upload a Python File or Project ZIP",
    type=["py", "zip"],
    help="Supported formats: .py and .zip."
)

analysis_project_path = project_path
uploaded_python_count = 0
is_uploaded_project = False

if uploaded_file is not None:

    try:

        analysis_project_path, uploaded_python_count = (
            extract_uploaded_project(uploaded_file)
        )

        is_uploaded_project = True

        st.success(
            f"Project uploaded successfully: {uploaded_file.name}"
        )

        st.metric(
            "Python Files in Uploaded Project",
            uploaded_python_count
        )

        uploaded_python_files = get_python_files(
            analysis_project_path
        )

        st.subheader("Uploaded Project Files")

        for file_name in uploaded_python_files:

            st.write("📄", file_name)

        if uploaded_file.name.lower().endswith(".py"):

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

                st.error(
                    result["message"]
                )

    except zipfile.BadZipFile:

        st.error(
            "Invalid ZIP file. Please upload a valid Python project ZIP."
        )

        analysis_project_path = project_path
        is_uploaded_project = False

    except Exception as error:

        st.error(
            f"Unable to process uploaded project: {error}"
        )

        analysis_project_path = project_path
        is_uploaded_project = False

else:

    st.info(
        "Upload a .py file or .zip project to analyze your own code. "
        "Without an upload, TraceMap uses its current project folder."
    )


# --------------------------------------------------
# ANALYSIS PROJECT FILE LIST
# --------------------------------------------------

project_python_files = get_python_files(
    analysis_project_path
)

st.divider()


# --------------------------------------------------
# DEPENDENCY ANALYSIS
# --------------------------------------------------

st.header("🔗 Dependency Analysis")

if st.button(
    "Scan Uploaded Project" if is_uploaded_project
    else "Scan TraceMap Project"
):

    dependencies = analyze_dependencies(
        analysis_project_path
    )

    st.success(
        "Project Scan Completed!"
    )

    total_dependencies = sum(
        len(imports)
        for imports in dependencies.values()
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Python Modules",
        len(dependencies)
    )

    col2.metric(
        "Total Dependencies",
        total_dependencies
    )

    st.subheader("Python Files Found")

    for file_name in dependencies:

        st.write("📄", file_name)

    st.subheader("File Dependencies")

    for file_name, imports in dependencies.items():

        st.write(f"**{file_name}**")

        st.write(
            "Imports:",
            imports
        )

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

        st.info(
            "No dependencies found to display."
        )


st.divider()


# --------------------------------------------------
# CHANGE IMPACT ANALYSIS
# --------------------------------------------------

st.header("🔍 Change Impact Analysis")

if project_python_files:

    changed_file = st.selectbox(
        "Select the file that has been changed:",
        project_python_files,
        key="changed_project_file"
    )

    if st.button("Analyze Change Impact"):

        impacted_files = analyze_change_impact(
            analysis_project_path,
            changed_file
        )

        st.subheader(
            "Impact Analysis Results"
        )

        if impacted_files:

            st.warning(
                "Affected files found!"
            )

            for file in impacted_files:

                st.write("⚠️", file)

            dependencies = analyze_dependencies(
                analysis_project_path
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

                    st.warning(
                        item["priority"]
                    )

                st.divider()

                show_research_dashboard(
                    risk_results,
                    priority_list
                )

        else:

            st.success(
                "No dependent files found for the selected file."
            )

else:

    st.info(
        "No Python files found in the selected project."
    )


# --------------------------------------------------
# SCALABILITY EVALUATION DASHBOARD
# --------------------------------------------------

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

        scalability_df = pd.read_csv(
            csv_path
        )

        st.subheader(
            "Project Scalability Results"
        )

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


# --------------------------------------------------
# REAL-WORLD EVALUATION DASHBOARD
# --------------------------------------------------

st.divider()

show_real_world_evaluation()


# --------------------------------------------------
# TEST SELECTION RESEARCH DASHBOARD
# --------------------------------------------------

st.divider()

show_test_selection_dashboard()


# --------------------------------------------------
# MUTATION TESTING EVALUATION DASHBOARD
# --------------------------------------------------

st.divider()

show_mutation_dashboard(
    project_path
)


# --------------------------------------------------
# APPLICATION FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "TraceMap | Dynamic Software Change Impact "
    "and Risk Analysis System"
)
