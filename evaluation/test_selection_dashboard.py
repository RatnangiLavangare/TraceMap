
import os
import pandas as pd
import streamlit as st


def show_test_selection_dashboard():

    st.header("🧪 Test Selection Research Dashboard")

    evaluation_dir = os.path.dirname(
        os.path.abspath(__file__)
    )

    # --------------------------------------------------
    # 1. REPEATED EXPERIMENT RESULTS
    # --------------------------------------------------

    repeated_csv = os.path.join(
        evaluation_dir,
        "test_selection_repeated_results.csv"
    )

    st.subheader("Repeated Experimental Results")

    if not os.path.exists(repeated_csv):

        st.warning(
            "Repeated experiment results not found."
        )

    else:

        try:

            df = pd.read_csv(repeated_csv)

            if df.empty:

                st.info("No repeated experiment results available.")

            else:

                required_columns = [
                    "Changed Module",
                    "Impacted Modules",
                    "Full Tests",
                    "Selected Tests",
                    "Test Reduction (%)",
                    "Full Average Time",
                    "Selected Average Time",
                    "Full Median Time",
                    "Selected Median Time",
                    "Time Saving (%)",
                    "Repeated Runs",
                    "Full Passed",
                    "Selected Passed",
                    "Full Failed",
                    "Selected Failed",
                    "Full Errors",
                    "Selected Errors"
                ]

                missing = [
                    column for column in required_columns
                    if column not in df.columns
                ]

                if missing:

                    st.error(
                        f"Missing columns: {missing}"
                    )

                else:

                    st.dataframe(
                        df,
                        use_container_width=True,
                        hide_index=True
                    )

                    # Summary metrics
                    st.subheader("Research Summary")

                    col1, col2, col3, col4 = st.columns(4)

                    col1.metric(
                        "Modules Evaluated",
                        len(df)
                    )

                    col2.metric(
                        "Average Test Reduction",
                        f"{df['Test Reduction (%)'].mean():.2f}%"
                    )

                    col3.metric(
                        "Average Time Saving",
                        f"{df['Time Saving (%)'].mean():.2f}%"
                    )

                    col4.metric(
                        "Repeated Runs",
                        int(df["Repeated Runs"].sum())
                    )

                    st.divider()

                    # Test count comparison
                    st.subheader(
                        "Full Tests vs Selected Tests"
                    )

                    test_chart = df.set_index(
                        "Changed Module"
                    )[[
                        "Full Tests",
                        "Selected Tests"
                    ]]

                    st.bar_chart(test_chart)

                    # Test reduction
                    st.subheader(
                        "Test Reduction Comparison"
                    )

                    reduction_chart = df.set_index(
                        "Changed Module"
                    )[["Test Reduction (%)"]]

                    st.bar_chart(reduction_chart)

                    # Average execution time
                    st.subheader(
                        "Average Execution Time Comparison"
                    )

                    average_chart = df.set_index(
                        "Changed Module"
                    )[[
                        "Full Average Time",
                        "Selected Average Time"
                    ]]

                    st.bar_chart(average_chart)

                    # Median execution time
                    st.subheader(
                        "Median Execution Time Comparison"
                    )

                    median_chart = df.set_index(
                        "Changed Module"
                    )[[
                        "Full Median Time",
                        "Selected Median Time"
                    ]]

                    st.bar_chart(median_chart)

                    # Time saving
                    st.subheader(
                        "Time Saving Comparison"
                    )

                    saving_chart = df.set_index(
                        "Changed Module"
                    )[["Time Saving (%)"]]

                    st.bar_chart(saving_chart)

                    # Test execution status
                    st.subheader(
                        "Test Execution Status"
                    )

                    status_chart = df.set_index(
                        "Changed Module"
                    )[[
                        "Full Passed",
                        "Selected Passed",
                        "Full Failed",
                        "Selected Failed"
                    ]]

                    st.bar_chart(status_chart)

                    # Failure and error validation
                    total_failures = (
                        df["Full Failed"].sum()
                        + df["Selected Failed"].sum()
                        + df["Full Errors"].sum()
                        + df["Selected Errors"].sum()
                    )

                    if total_failures == 0:

                        st.success(
                            "All recorded full-suite and selected-test "
                            "experiments completed without failures or errors."
                        )

                    else:

                        st.warning(
                            f"Total recorded failures/errors: {total_failures}"
                        )

                    st.caption(
                        "Each module's timing is the average or median "
                        "of five repeated runs. Results are specific to "
                        "the evaluated ItsDangerous project and environment."
                    )

        except Exception as error:

            st.error(
                f"Unable to load repeated results: {error}"
            )

    # --------------------------------------------------
    # 2. ORIGINAL SINGLE-RUN RESULTS
    # --------------------------------------------------

    st.divider()

    st.subheader("Earlier Single-Run Results")

    single_csv = os.path.join(
        evaluation_dir,
        "test_selection_results.csv"
    )

    if not os.path.exists(single_csv):

        st.info(
            "Earlier single-run results are not available."
        )

    else:

        try:

            single_df = pd.read_csv(single_csv)

            if not single_df.empty:

                st.dataframe(
                    single_df,
                    use_container_width=True,
                    hide_index=True
                )

                st.caption(
                    "These are earlier preliminary single-run "
                    "observations, shown separately from repeated experiments."
                )

            else:

                st.info("No single-run results available.")

        except Exception as error:

            st.error(
                f"Unable to load earlier results: {error}"
            )
