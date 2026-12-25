
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import csv
import time
import statistics
import tempfile
import matplotlib.pyplot as plt

from analyzer.change_impact import analyze_change_impact


def create_scalability_graph():

    project_sizes = [10, 50, 100, 500]

    number_of_runs = 10
    warmup_runs = 2

    average_times = []
    results = []

    print("\nTraceMap Scalability Evaluation")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temp_dir:

        for size in project_sizes:

            project_path = os.path.join(
                temp_dir,
                f"project_{size}"
            )

            os.makedirs(project_path)

            # Generate synthetic Python project

            for i in range(size):

                file_path = os.path.join(
                    project_path,
                    f"module_{i}.py"
                )

                with open(
                    file_path,
                    "w",
                    encoding="utf-8"
                ) as file:

                    if i == 0:

                        file.write(
                            "def start():\n"
                            "    return 'Start'\n"
                        )

                    else:

                        file.write(
                            f"import module_{i - 1}\n"
                            f"def function_{i}():\n"
                            f"    return module_{i - 1}\n"
                        )

            # Warm-up

            for _ in range(warmup_runs):

                analyze_change_impact(
                    project_path,
                    "module_0.py"
                )

            execution_times = []
            impacted = []

            # Actual measurements

            for _ in range(number_of_runs):

                start_time = time.perf_counter()

                impacted = analyze_change_impact(
                    project_path,
                    "module_0.py"
                )

                end_time = time.perf_counter()

                execution_times.append(
                    end_time - start_time
                )

            average_time = statistics.mean(
                execution_times
            )

            median_time = statistics.median(
                execution_times
            )

            average_times.append(average_time)

            results.append({
                "Project Size": size,
                "Impacted Files": len(impacted),
                "Average Execution Time": round(average_time, 6),
                "Median Execution Time": round(median_time, 6)
            })

            print("\nProject Size:", size)
            print("Impacted Files:", len(impacted))
            print("Average Time:", round(average_time, 6), "seconds")
            print("Median Time:", round(median_time, 6), "seconds")

    # Save actual results to CSV

    evaluation_dir = os.path.dirname(
        os.path.abspath(__file__)
    )

    csv_path = os.path.join(
        evaluation_dir,
        "scalability_results.csv"
    )

    with open(
        csv_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=results[0].keys()
        )

        writer.writeheader()
        writer.writerows(results)

    # Generate graph

    plt.figure(figsize=(9, 5))

    plt.plot(
        project_sizes,
        average_times,
        marker="o",
        linewidth=2
    )

    plt.title("TraceMap Scalability Evaluation")
    plt.xlabel("Project Size (Number of Python Files)")
    plt.ylabel("Average Execution Time (Seconds)")

    plt.xticks(project_sizes)
    plt.grid(True)
    plt.tight_layout()

    graph_path = os.path.join(
        evaluation_dir,
        "scalability_graph.png"
    )

    plt.savefig(
        graph_path,
        dpi=300
    )

    plt.close()

    print("\nScalability results saved successfully!")
    print("CSV:", csv_path)
    print("Graph:", graph_path)


if __name__ == "__main__":
    create_scalability_graph()
