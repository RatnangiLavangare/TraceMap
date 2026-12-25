
import os
import re
import sys
import time
import subprocess

import pandas as pd
import streamlit as st

from analyzer.dependency_analyzer import analyze_dependencies
from analyzer.change_impact import analyze_change_impact
from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority


TEST_MAPPING = {
    "encoding": "test_encoding.py",
    "serializer": "test_serializer.py",
    "signer": "test_signer.py",
    "timed": "test_timed.py",
    "url_safe": "test_url_safe.py"
}


def show_real_world_evaluation():

    st.header("Real-World Evaluation")

    st.write(
        "Dynamic evaluation using an external Python project."
    )

    default_path = os.path.abspath(
        os.path.join(os.getcwd(), "..", "itsdangerous")
    )

    project_path = st.text_input(
        "Enter Python project folder path:",
        value=default_path
    )

    if not os.path.isdir(project_path):
        st.warning("Project folder not found. Check the path.")
        return

    if st.button("Run Real-World Analysis"):

        with st.spinner("Scanning project..."):

            dependencies = analyze_dependencies(project_path)
            modules = set(dependencies.keys())

            def resolve_internal_dependency(imported):

                matches = [
                    module
                    for module in modules
                    if (
                        imported == module
                        or imported.startswith(module + ".")
                    )
                ]

                return max(matches, key=len) if matches else None

            internal_edges = set()

            for module, imports in dependencies.items():

                for imported in imports:

                    target = resolve_internal_dependency(imported)

                    if target and target != module:
                        internal_edges.add((module, target))

        for key in [
            "rw_impacted",
            "rw_risks",
            "rw_priorities",
            "rw_changed_file",
            "rw_test_output",
            "rw_test_summary"
        ]:
            st.session_state.pop(key, None)

        st.session_state["rw_dependencies"] = dependencies
        st.session_state["rw_project_path"] = project_path
        st.session_state["rw_modules"] = sorted(modules)
        st.session_state["rw_internal_edges"] = len(internal_edges)

        st.success("Project scan completed successfully!")

    if "rw_dependencies" not in st.session_state:
        st.info("Click Run Real-World Analysis to start.")
        return

    dependencies = st.session_state["rw_dependencies"]
    modules = st.session_state["rw_modules"]

    col1, col2 = st.columns(2)

    col1.metric("Source Modules", len(modules))
    col2.metric(
        "Internal Dependency Edges",
        st.session_state["rw_internal_edges"]
    )

    st.subheader("Detected Python Modules")

    st.dataframe(
        pd.DataFrame({"Module": modules}),
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    st.subheader("Dynamic Change Impact Analysis")

    changed_file = st.selectbox(
        "Select changed Python module:",
        modules
    )

    if st.button("Analyze Selected Change"):

        impacted_files = analyze_change_impact(
            st.session_state["rw_project_path"],
            changed_file
        )

        risk_results = calculate_risk(
            impacted_files,
            dependencies
        )

        priority_list = calculate_testing_priority(
            risk_results
        )

        st.session_state["rw_impacted"] = impacted_files
        st.session_state["rw_risks"] = risk_results
        st.session_state["rw_priorities"] = priority_list
        st.session_state["rw_changed_file"] = changed_file

        st.session_state.pop("rw_test_output", None)
        st.session_state.pop("rw_test_summary", None)

    if "rw_risks" in st.session_state:

        st.write(
            "Changed Module:",
            st.session_state["rw_changed_file"]
        )

        impacted = st.session_state["rw_impacted"]
        risks = st.session_state["rw_risks"]
        priorities = st.session_state["rw_priorities"]

        st.metric("Impacted Modules", len(impacted))

        st.subheader("Impacted Modules")

        if impacted:
            for module in impacted:
                st.write("⚠️", module)
        else:
            st.info("No dependent modules found.")

        st.subheader("Risk Analysis Results")

        if risks:

            risk_df = pd.DataFrame(risks)

            st.dataframe(
                risk_df,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("Risk Score Visualization")

            st.bar_chart(
                risk_df.set_index("file")["risk_score"]
            )

            st.subheader("Testing Priority")

            st.dataframe(
                pd.DataFrame(priorities),
                use_container_width=True,
                hide_index=True
            )

        # LIVE TEST EXECUTION

        st.divider()

        st.header("Live Test Execution")

        st.write(
            "Run actual pytest tests related to the changed "
            "and impacted modules."
        )

        if st.button("Run Live Tests"):

            project_path = st.session_state["rw_project_path"]

            tests_dir = os.path.join(
                project_path,
                "tests",
                "test_itsdangerous"
            )

            if not os.path.isdir(tests_dir):

                st.error("ItsDangerous test folder not found.")

            else:

                selected_modules = [
                    st.session_state["rw_changed_file"]
                ] + impacted

                test_files = []

                for module in selected_modules:

                    module_name = module.split(".")[-1]

                    test_name = TEST_MAPPING.get(module_name)

                    if test_name and test_name not in test_files:
                        test_files.append(test_name)

                test_paths = [
                    os.path.join(tests_dir, name)
                    for name in test_files
                    if os.path.isfile(
                        os.path.join(tests_dir, name)
                    )
                ]

                if not test_paths:

                    st.warning(
                        "No matching test files found for these modules."
                    )

                else:

                    command = [
                        sys.executable,
                        "-m",
                        "pytest",
                        "-q"
                    ] + test_paths

                    st.write("Selected test files:")

                    for path in test_paths:
                        st.write(os.path.basename(path))

                    try:

                        with st.spinner(
                            "Running actual pytest tests..."
                        ):

                            start_time = time.perf_counter()

                            result = subprocess.run(
                                command,
                                cwd=project_path,
                                capture_output=True,
                                text=True,
                                timeout=300,
                                check=False
                            )

                            execution_time = (
                                time.perf_counter() - start_time
                            )

                        output = (
                            result.stdout
                            + "\n"
                            + result.stderr
                        )

                        passed = sum(
                            int(value)
                            for value in re.findall(
                                r"(\d+) passed",
                                output
                            )
                        )

                        failed = sum(
                            int(value)
                            for value in re.findall(
                                r"(\d+) failed",
                                output
                            )
                        )

                        errors = sum(
                            int(value)
                            for value in re.findall(
                                r"(\d+) error",
                                output
                            )
                        )

                        skipped = sum(
                            int(value)
                            for value in re.findall(
                                r"(\d+) skipped",
                                output
                            )
                        )

                        st.session_state["rw_test_output"] = output

                        st.session_state["rw_test_summary"] = {
                            "passed": passed,
                            "failed": failed,
                            "errors": errors,
                            "skipped": skipped,
                            "execution_time": round(
                                execution_time, 3
                            ),
                            "return_code": result.returncode
                        }

                    except subprocess.TimeoutExpired:

                        st.error(
                            "Test execution timed out after 300 seconds."
                        )

                    except Exception as error:

                        st.error(
                            f"Test execution error: {error}"
                        )

        if "rw_test_summary" in st.session_state:

            summary = st.session_state["rw_test_summary"]

            st.subheader("Live Test Results")

            col1, col2 = st.columns(2)
            col3, col4 = st.columns(2)

            col1.metric("Passed", summary["passed"])
            col2.metric("Failed", summary["failed"])
            col3.metric("Errors", summary["errors"])
            col4.metric("Skipped", summary["skipped"])

            st.metric(
                "Execution Time",
                f'{summary["execution_time"]} seconds'
            )

            if summary["return_code"] == 0:
                st.success("Pytest execution completed successfully.")
            else:
                st.warning(
                    "Pytest finished with failures or errors. "
                    "Check the output below."
                )

            with st.expander("View Full Pytest Output"):
                st.code(
                    st.session_state["rw_test_output"],
                    language="text"
                )

    st.divider()

    st.subheader("Previously Recorded Test Results")

    st.caption(
        "Historical ItsDangerous test results. "
        "For fresh results, use Run Live Tests above."
    )

    test_df = pd.DataFrame({
        "Test File": [
            "test_timed.py",
            "test_serializer.py",
            "test_signer.py",
            "test_url_safe.py",
            "test_encoding.py"
        ],
        "Previously Passed": [101, 41, 17, 130, 8],
        "Previously Total": [101, 41, 17, 130, 8]
    })

    st.dataframe(
        test_df,
        use_container_width=True,
        hide_index=True
    )
