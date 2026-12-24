
import streamlit as st
import pandas as pd
import plotly.express as px


def show_research_dashboard(risk_results, priority_results):

    st.header("🔬 Research Results & Evaluation")

    if not risk_results:

        st.info("No risk evaluation data available yet.")
        return

    risk_df = pd.DataFrame(risk_results)

    priority_df = pd.DataFrame(priority_results)

    # RISK DISTRIBUTION

    risk_counts = (
        risk_df["risk_level"]
        .value_counts()
        .reindex(["High", "Medium", "Low"], fill_value=0)
    )

    high_count = int(risk_counts["High"])
    medium_count = int(risk_counts["Medium"])
    low_count = int(risk_counts["Low"])

    st.subheader("Risk Distribution")

    col1, col2, col3 = st.columns(3)

    col1.metric("High Risk Files", high_count)
    col2.metric("Medium Risk Files", medium_count)
    col3.metric("Low Risk Files", low_count)

    risk_chart_data = pd.DataFrame({
        "Risk Level": risk_counts.index,
        "Number of Files": risk_counts.values
    })

    risk_chart = px.bar(
        risk_chart_data,
        x="Risk Level",
        y="Number of Files",
        title="Risk Level Distribution",
        color="Risk Level",
        category_orders={
            "Risk Level": ["High", "Medium", "Low"]
        }
    )

    st.plotly_chart(
        risk_chart,
        use_container_width=True
    )

    st.divider()

    # TESTING PRIORITY DISTRIBUTION

    st.subheader("Testing Priority Distribution")

    if not priority_df.empty:

        priority_counts = (
            priority_df["priority"]
            .value_counts()
            .reindex(
                [
                    "P1 - Test First",
                    "P2 - Test Soon",
                    "P3 - Normal Testing"
                ],
                fill_value=0
            )
        )

        priority_chart_data = pd.DataFrame({
            "Testing Priority": priority_counts.index,
            "Number of Files": priority_counts.values
        })

        priority_chart = px.bar(
            priority_chart_data,
            x="Testing Priority",
            y="Number of Files",
            title="Testing Priority Distribution"
        )

        st.plotly_chart(
            priority_chart,
            use_container_width=True
        )

    else:

        st.info("No testing priority data available.")

    st.divider()

    # RISK SCORE DISTRIBUTION

    st.subheader("Risk Score Distribution")

    score_chart = px.histogram(
        risk_df,
        x="risk_score",
        nbins=10,
        title="Distribution of Risk Scores",
        labels={
            "risk_score": "Risk Score",
            "count": "Number of Files"
        }
    )

    st.plotly_chart(
        score_chart,
        use_container_width=True
    )

    st.divider()

    # RISK EVALUATION TABLE

    st.subheader("Detailed Research Results")

    display_columns = [
        "file",
        "risk_score",
        "risk_level"
    ]

    st.dataframe(
        risk_df[display_columns],
        use_container_width=True
    )
