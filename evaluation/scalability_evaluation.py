
import matplotlib.pyplot as plt

def create_scalability_graph():

    project_sizes = [10, 50, 100, 500]

    average_times = [
        0.010345,
        0.023776,
        0.174001,
        0.329337
    ]

    plt.figure(figsize=(9, 5))

    plt.plot(
        project_sizes,
        average_times,
        marker="o",
        linewidth=2
    )

    plt.title(
        "TraceMap Scalability Evaluation"
    )

    plt.xlabel(
        "Project Size (Number of Python Files)"
    )

    plt.ylabel(
        "Average Execution Time (Seconds)"
    )

    plt.xticks(project_sizes)

    plt.grid(True)

    plt.tight_layout()

    plt.savefig(
        "evaluation/scalability_graph.png",
        dpi=300
    )

    plt.show()

    print(
        "Scalability graph saved successfully!"
    )

if __name__ == "__main__":
    create_scalability_graph()