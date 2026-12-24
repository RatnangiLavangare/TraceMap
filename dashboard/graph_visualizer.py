import networkx as nx
import plotly.graph_objects as go


def create_dependency_graph(dependencies, risk_results=None):

    graph = nx.DiGraph()

    risk_results = risk_results or []

    risk_map = {
        item["file"].replace("\\", "/").replace("/", ".").removesuffix(".py"): item["risk_level"]
        for item in risk_results
    }

    for file_name in dependencies:
        graph.add_node(file_name)

    for file_name, imports in dependencies.items():

        for imported in imports:

            imported_name = imported.split(".")[-1]

            for target_file in dependencies:

                target_name = target_file.replace(".py", "")

                if imported_name == target_name:
                    graph.add_edge(file_name, target_file)

    if len(graph.nodes) == 0:
        return None

    positions = nx.spring_layout(graph, seed=42)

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
        line=dict(width=1, color="gray"),
        hoverinfo="none"
    )

    node_x = []
    node_y = []
    node_colors = []

    for node in graph.nodes():

        x, y = positions[node]

        node_x.append(x)
        node_y.append(y)

        module_name = node.replace("\\", "/").replace("/", ".").removesuffix(".py")

        risk_level = risk_map.get(module_name, "Low")

        if risk_level == "High":
            node_colors.append("red")

        elif risk_level == "Medium":
            node_colors.append("orange")

        else:
            node_colors.append("green")

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        text=list(graph.nodes()),
        textposition="bottom center",
        marker=dict(
            size=25,
            color=node_colors
        ),
        hoverinfo="text"
    )

    figure = go.Figure(
        data=[edge_trace, node_trace]
    )

    figure.update_layout(
        title="TraceMap - Risk-Based Dependency Graph",
        showlegend=False,
        height=550,
        template="plotly_white"
    )

    return figure