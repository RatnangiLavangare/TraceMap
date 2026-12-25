
import os
import sys
import time
import statistics
from collections import deque

sys.path.insert(
    0,
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority


def find_impacted_files(dependencies, changed_file):

    reverse_dependencies = {
        module: set()
        for module in dependencies
    }

    for module, imports in dependencies.items():

        for imported in imports:

            if imported in reverse_dependencies:
                reverse_dependencies[imported].add(module)

    impacted = []
    visited = {changed_file}
    queue = deque([changed_file])

    while queue:

        current = queue.popleft()

        for dependent in sorted(
            reverse_dependencies.get(current, set())
        ):

            if dependent not in visited:

                visited.add(dependent)
                impacted.append(dependent)
                queue.append(dependent)

    return impacted, reverse_dependencies


def baseline_ranking(impacted, reverse_dependencies):

    return sorted(
        impacted,
        key=lambda module: (
            -len(reverse_dependencies.get(module, set())),
            module
        )
    )


def calculate_ranking_metrics(
    ranking,
    expected_important_files
):

    expected = set(expected_important_files)

    if not expected:

        return {
            "top_1_accuracy": 0,
            "precision_at_3": 0,
            "recall_at_3": 0,
            "f1_score_at_3": 0,
            "mrr": 0,
            "average_rank": 0
        }

    top_1_accuracy = (
        1.0 if ranking and ranking[0] in expected else 0.0
    )

    top_3 = ranking[:3]

    relevant_in_top_3 = len(
        set(top_3) & expected
    )

    precision_at_3 = (
        relevant_in_top_3 / 3
    )

    recall_at_3 = (
        relevant_in_top_3 / len(expected)
    )

    if precision_at_3 + recall_at_3:

        f1_score_at_3 = (
            2 * precision_at_3 * recall_at_3
            / (precision_at_3 + recall_at_3)
        )

    else:

        f1_score_at_3 = 0

    reciprocal_rank = 0

    for position, file in enumerate(ranking, start=1):

        if file in expected:

            reciprocal_rank = 1 / position
            break

    ranks = []

    for file in expected:

        if file in ranking:

            ranks.append(ranking.index(file) + 1)

        else:

            ranks.append(len(ranking) + 1)

    average_rank = statistics.mean(ranks)

    return {
        "top_1_accuracy": round(top_1_accuracy, 3),
        "precision_at_3": round(precision_at_3, 3),
        "recall_at_3": round(recall_at_3, 3),
        "f1_score_at_3": round(f1_score_at_3, 3),
        "mrr": round(reciprocal_rank, 3),
        "average_rank": round(average_rank, 3)
    }


def evaluate_scenario(
    scenario_name,
    dependencies,
    changed_file,
    expected_important_files
):

    impacted, reverse_dependencies = find_impacted_files(
        dependencies,
        changed_file
    )

    number_of_runs = 30
    iterations_per_run = 100

    baseline_times = []
    tracemap_times = []

    # Warm-up

    for _ in range(5):

        baseline_ranking(
            impacted,
            reverse_dependencies
        )

        risk_results = calculate_risk(
            impacted,
            dependencies
        )

        calculate_testing_priority(risk_results)

    # Repeated execution measurements

    for _ in range(number_of_runs):

        baseline_start = time.perf_counter()

        for _ in range(iterations_per_run):

            baseline_result = baseline_ranking(
                impacted,
                reverse_dependencies
            )

        baseline_elapsed = (
            time.perf_counter() - baseline_start
        )

        baseline_times.append(
            baseline_elapsed / iterations_per_run
        )

        tracemap_start = time.perf_counter()

        for _ in range(iterations_per_run):

            risk_results = calculate_risk(
                impacted,
                dependencies
            )

            tracemap_result = calculate_testing_priority(
                risk_results
            )

        tracemap_elapsed = (
            time.perf_counter() - tracemap_start
        )

        tracemap_times.append(
            tracemap_elapsed / iterations_per_run
        )

    # Timing statistics

    baseline_mean = statistics.mean(baseline_times)
    baseline_median = statistics.median(baseline_times)

    tracemap_mean = statistics.mean(tracemap_times)
    tracemap_median = statistics.median(tracemap_times)

    # Final rankings

    baseline_result = baseline_ranking(
        impacted,
        reverse_dependencies
    )

    risk_results = calculate_risk(
        impacted,
        dependencies
    )

    tracemap_result = calculate_testing_priority(
        risk_results
    )

    tracemap_ranking = [
        item["file"]
        for item in tracemap_result
    ]

    # Ranking metrics

    baseline_metrics = calculate_ranking_metrics(
        baseline_result,
        expected_important_files
    )

    tracemap_metrics = calculate_ranking_metrics(
        tracemap_ranking,
        expected_important_files
    )

    return {

        "scenario": scenario_name,
        "changed_file": changed_file,
        "impacted_files": len(impacted),

        "baseline_ranking": baseline_result,
        "tracemap_ranking": tracemap_ranking,

        "baseline_metrics": baseline_metrics,
        "tracemap_metrics": tracemap_metrics,

        "baseline_mean_time": baseline_mean,
        "baseline_median_time": baseline_median,

        "tracemap_mean_time": tracemap_mean,
        "tracemap_median_time": tracemap_median

    }


def run_experiments():

    scenarios = [

        {
            "name": "Core Dependency Scenario",

            "dependencies": {

                "core": [],
                "auth": ["core"],
                "payment": ["core"],
                "invoice": ["core", "payment"],
                "report": ["core", "invoice"],
                "notification": ["core"],
                "audit": ["core", "payment"]

            },

            "changed_file": "core",

            "expected_important_files": [
                "payment",
                "invoice",
                "audit"
            ]
        },

        {
            "name": "Database Dependency Scenario",

            "dependencies": {

                "database": [],
                "auth": ["database"],
                "profile": ["database"],
                "session": ["auth", "database"],
                "billing": ["database", "session"],
                "analytics": ["database", "billing"],
                "logging": ["database"]

            },

            "changed_file": "database",

            "expected_important_files": [
                "billing",
                "analytics",
                "session"
            ]
        }

    ]

    results = []

    print("\nTRACEMAP EXPERIMENTAL EVALUATION")
    print("=" * 65)

    print("Repeated Runs:", 30)
    print("Iterations Per Run:", 100)

    for scenario in scenarios:

        result = evaluate_scenario(
            scenario["name"],
            scenario["dependencies"],
            scenario["changed_file"],
            scenario["expected_important_files"]
        )

        results.append(result)

        print("\nScenario:", result["scenario"])

        print(
            "Changed File:",
            result["changed_file"]
        )

        print(
            "Impacted Files:",
            result["impacted_files"]
        )

        print("\nBaseline Ranking:")
        print(result["baseline_ranking"])

        print("\nTraceMap Ranking:")
        print(result["tracemap_ranking"])

        print("\nBaseline Metrics:")
        print(result["baseline_metrics"])

        print("\nTraceMap Metrics:")
        print(result["tracemap_metrics"])

        print("\nExecution Time (per operation):")

        print(
            "Baseline Mean:",
            round(
                result["baseline_mean_time"] * 1_000_000,
                3
            ),
            "microseconds"
        )

        print(
            "Baseline Median:",
            round(
                result["baseline_median_time"] * 1_000_000,
                3
            ),
            "microseconds"
        )

        print(
            "TraceMap Mean:",
            round(
                result["tracemap_mean_time"] * 1_000_000,
                3
            ),
            "microseconds"
        )

        print(
            "TraceMap Median:",
            round(
                result["tracemap_median_time"] * 1_000_000,
                3
            ),
            "microseconds"
        )

        print("-" * 65)

    return results


if __name__ == "__main__":
    run_experiments()
