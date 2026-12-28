
import streamlit as st
import os
import io
import tempfile
import zipfile
import shutil
import pandas as pd

from analyzer.dependency_analyzer import analyze_dependencies
from analyzer.change_impact import analyze_change_impact
from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority
from dashboard.graph_visualizer import create_dependency_graph


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="TraceMap",
    page_icon=os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "tracemap-icon.jpeg"
    ),
    layout="wide"
)

EXCLUDED_DIRS = {
    ".venv",
    "__pycache__",
    ".git",
    ".pytest_cache",
    "venv",
    "env",
    "node_modules"
}


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def get_python_files(project_folder):

    python_files = []

    for root, dirs, files in os.walk(project_folder):

        dirs[:] = [
            folder for folder in dirs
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

        # SINGLE PYTHON FILE

        if file_name.endswith(".py"):

            safe_name = os.path.basename(
                uploaded_file.name
            )

            file_path = os.path.join(
                temp_folder,
                safe_name
            )

            with open(file_path, "wb") as file:
                file.write(uploaded_file.getvalue())

            return temp_folder, 1

        # ZIP PROJECT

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
                    member for member in members
                    if not member.is_dir()
                ]

                if not file_members:
                    raise ValueError(
                        "The ZIP file is empty."
                    )

                # DETECT COMMON ROOT FOLDER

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

                # VALIDATE AND EXTRACT

                for member in file_members:

                    normalized_name = member.filename.replace(
                        "\\", "/"
                    )

                    parts = normalized_name.split("/")

                    if (
                        normalized_name.startswith("/")
                        or ".." in parts
                        or (parts and ":" in parts[0])
                        or not normalized_name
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
# APPLICATION HEADER
# --------------------------------------------------

st.title("🔍 TraceMap")

st.subheader(
    "Dynamic Software Change Impact and Risk Analysis"
)

st.write(
    "Understand software dependencies, identify affected "
    "files and prioritize testing after code changes."
)

st.divider()


# --------------------------------------------------
# PROJECT UPLOAD
# --------------------------------------------------

st.sidebar.title("📁 Project")

uploaded_file = st.sidebar.file_uploader(
    "Upload Python Project",
    type=["py", "zip"],
    help="Upload a Python file or complete Python project ZIP."
)

project_path = os.getcwd()

analysis_project_path = project_path
is_uploaded_project = False
uploaded_python_count = 0

if uploaded_file is not None:

    try:

        analysis_project_path, uploaded_python_count = (
            extract_uploaded_project(uploaded_file)
        )

        is_uploaded_project = True

        st.sidebar.success(
            "Project uploaded successfully!"
        )

        st.sidebar.metric(
            "Python Files",
            uploaded_python_count
        )

    except Exception as error:

        st.sidebar.error(
            f"Upload failed: {error}"
        )

        analysis_project_path = project_path
        is_uploaded_project = False


project_python_files = get_python_files(
    analysis_project_path
)

if not project_python_files:

    st.warning(
        "No Python files found. Please upload a valid Python project."
    )

    st.stop()


# --------------------------------------------------
# PROJECT OVERVIEW
# --------------------------------------------------

overview_tab, dependency_tab, impact_tab = st.tabs([
    "🏠 Project Overview",
    "🔗 Dependencies",
    "🔍 Change Impact"
])


with overview_tab:

    st.header("Project Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Python Modules",
        len(project_python_files)
    )

    col2.metric(
        "Project Type",
        "Uploaded Project" if is_uploaded_project
        else "Local Project"
    )

    col3.metric(
        "Project Status",
        "Ready"
    )

    st.divider()

    st.subheader("Project Files")

    for file_name in project_python_files:

        st.write("📄", file_name)

    st.info(
        "Select the Dependencies tab to analyze the "
        "relationships between project files."
    )


# --------------------------------------------------
# DEPENDENCY ANALYSIS
# --------------------------------------------------

with dependency_tab:

    st.header("Dependency Analysis")

    st.write(
        "Discover how Python modules depend on each other."
    )

    if st.button(
        "Scan Project",
        type="primary",
        key="scan_project"
    ):

        with st.spinner(
            "Analyzing project dependencies..."
        ):

            dependencies = analyze_dependencies(
                analysis_project_path
            )

            st.session_state["dependencies"] = dependencies

            st.session_state["scanned_project"] = (
                uploaded_file.name
                if is_uploaded_project
                else "local_project"
            )

    dependencies = st.session_state.get(
        "dependencies"
    )

    if dependencies is not None:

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

        st.subheader("Module Dependencies")

        for module, imports in dependencies.items():

            with st.expander(module):

                if imports:

                    for imported in imports:
                        st.write("→", imported)

                else:

                    st.write("No imports found.")

        st.subheader("Software Dependency Graph")

        graph_figure = create_dependency_graph(
            dependencies
        )

        if graph_figure:

            st.plotly_chart(
                graph_figure,
                use_container_width=True,
                key="dependency_graph"
            )

        else:

            st.info(
                "No dependency relationships available to visualize."
            )

    else:

        st.info(
            "Click Scan Project to analyze the uploaded project."
        )


# --------------------------------------------------
# CHANGE IMPACT ANALYSIS
# --------------------------------------------------

with impact_tab:

    st.header("Change Impact Analysis")

    st.write(
        "Select a changed file to discover directly and "
        "indirectly affected modules."
    )

    changed_file = st.selectbox(
        "Select Changed File",
        project_python_files,
        key="changed_project_file"
    )

    if st.button(
        "Analyze Change Impact",
        type="primary",
        key="analyze_impact"
    ):

        with st.spinner(
            "Analyzing change impact..."
        ):

            impacted_files = analyze_change_impact(
                analysis_project_path,
                changed_file
            )

            dependencies = analyze_dependencies(
                analysis_project_path
            )

            risk_results = calculate_risk(
                impacted_files,
                dependencies
            )

            priority_list = calculate_testing_priority(
                risk_results
            )

            st.session_state["impact_results"] = {
                "changed_file": changed_file,
                "impacted_files": impacted_files,
                "risk_results": risk_results,
                "priority_list": priority_list
            }

    results = st.session_state.get(
        "impact_results"
    )

    if results is not None:

        if results["changed_file"] != changed_file:

            st.info(
                "Select Analyze Change Impact to generate "
                "results for the newly selected file."
            )

        else:

            impacted_files = results["impacted_files"]
            risk_results = results["risk_results"]
            priority_list = results["priority_list"]

            st.divider()

            st.subheader(
                "Impact Analysis Results"
            )

            if impacted_files:

                st.warning(
                    f"{len(impacted_files)} affected files found."
                )

                for file in impacted_files:

                    st.write("⚠️", file)

                st.subheader("Risk Analysis")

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
                        "Overall Risk",
                        overall_level
                    )

                    col3.metric(
                        "Affected Files",
                        len(risk_results)
                    )

                    st.subheader(
                        "Risk-Based Dependency Graph"
                    )

                    dependencies = analyze_dependencies(
                        analysis_project_path
                    )

                    risk_graph = create_dependency_graph(
                        dependencies,
                        risk_results=risk_results
                    )

                    if risk_graph:

                        st.plotly_chart(
                            risk_graph,
                            use_container_width=True,
                            key="risk_dependency_graph"
                        )

                    st.subheader(
                        "File Risk Details"
                    )

                    risk_df = pd.DataFrame(
                        risk_results
                    )

                    display_columns = [
                        "file",
                        "risk_score",
                        "risk_level",
                        "direct_dependents",
                        "transitive_dependents",
                        "dependency_count"
                    ]

                    st.dataframe(
                        risk_df[display_columns],
                        use_container_width=True,
                        hide_index=True
                    )

                    st.subheader(
                        "Testing Priority"
                    )

                    priority_df = pd.DataFrame(
                        priority_list
                    )

                    st.dataframe(
                        priority_df,
                        use_container_width=True,
                        hide_index=True
                    )

                else:

                    st.info(
                        "No risk results available for the affected files."
                    )

            else:

                st.success(
                    "No dependent files found for the selected file."
                )


# --------------------------------------------------
# APPLICATION FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "TraceMap | Dynamic Software Change Impact "
    "and Risk Analysis System"
)
