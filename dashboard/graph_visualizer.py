
import networkx as nx
import plotly.graph_objects as go


def create_dependency_graph(dependencies, risk_results=None):

    graph = nx.DiGraph()

    risk_results = risk_results or []

    risk_map = {
        item["file"]: item["risk_level"]
        for item in risk_results
    }

    # Add all project files
    for module_name in dependencies:
        graph.add_node(module_name)

    # Create dependency connections
    for module_name, imports in dependencies.items():

        for imported in imports:

            for target in dependencies:

                if (
                    imported == target
                    or imported.startswith(target + ".")
                    or target.startswith(imported + ".")
                ):

                    if module_name != target:
                        graph.add_edge(module_name, target)

    if len(graph.nodes) == 0:
        return None

    positions = nx.spring_layout(
        graph,
        seed=42,
        k=1.5
    )

    edge_x = []
    edge_y = []

    for source, target in graph.edges():

        x0, y0 = positions[source]
        x1, y1 = positions[target]

        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    edge_trace = go.Scatter(
        x=edge_x,
        y=edge_y,
        mode="lines",
        line=dict(width=1.5, color="gray"),
        hoverinfo="none"
    )

    node_x = []
    node_y = []
    node_colors = []
    node_labels = []

    for node in graph.nodes():

        x, y = positions[node]

        node_x.append(x)
        node_y.append(y)

        risk_level = risk_map.get(node, "Low")

        if risk_level == "High":
            node_colors.append("red")

        elif risk_level == "Medium":
            node_colors.append("orange")

        else:
            node_colors.append("green")

        node_labels.append(
            f"File: {node}<br>Risk: {risk_level}"
        )

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        text=list(graph.nodes()),
        textposition="bottom center",
        hovertext=node_labels,
        hoverinfo="text",
        marker=dict(
            size=28,
            color=node_colors,
            line=dict(width=1, color="black")
        )
    )

    figure = go.Figure(
        data=[edge_trace, node_trace]
    )

    figure.update_layout(
        title="TraceMap - Risk-Based Dependency Graph",
        showlegend=False,
        height=600,
        template="plotly_white"
    )

    return figure

