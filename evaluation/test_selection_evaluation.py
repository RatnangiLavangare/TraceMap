
import os
import sys
import re
import time
import csv
import statistics
import subprocess
# Add project root to Python path

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


TEST_MAPPING = {
    "encoding": "test_encoding.py",
    "serializer": "test_serializer.py",
    "signer": "test_signer.py",
    "timed": "test_timed.py",
    "url_safe": "test_url_safe.py"
}

REPEATED_RUNS = 5


def run_pytest(project_path, test_paths):

    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q"
    ] + test_paths

    start_time = time.perf_counter()

    result = subprocess.run(
        command,
        cwd=project_path,
        capture_output=True,
        text=True,
        timeout=300,
        check=False
    )

    execution_time = time.perf_counter() - start_time

    output = result.stdout + "\n" + result.stderr

    def extract_count(pattern):
        matches = re.findall(pattern, output)
        return sum(int(value) for value in matches)

    summary = {
        "passed": extract_count(r"(\d+) passed"),
        "failed": extract_count(r"(\d+) failed"),
        "errors": extract_count(r"(\d+) error"),
        "skipped": extract_count(r"(\d+) skipped"),
        "execution_time": round(execution_time, 3),
        "return_code": result.returncode,
        "output": output
    }

    if result.returncode != 0:
        raise RuntimeError(
            "Pytest execution failed:\n" + output
        )

    total = (
        summary["passed"]
        + summary["failed"]
        + summary["errors"]
        + summary["skipped"]
    )

    if total == 0:
        raise RuntimeError(
            "Pytest did not report any collected test results.\n"
            + output
        )

    return summary


def evaluate_test_selection(project_path, changed_module):

    tests_dir = os.path.join(
        project_path,
        "tests",
        "test_itsdangerous"
    )

    if not os.path.isdir(tests_dir):
        raise FileNotFoundError(
            "ItsDangerous test directory not found."
        )

    all_test_files = sorted([
        file
        for file in os.listdir(tests_dir)
        if file.startswith("test_") and file.endswith(".py")
    ])

    if not all_test_files:
        raise FileNotFoundError("No test files found.")

    from analyzer.change_impact import analyze_change_impact

    impacted_modules = analyze_change_impact(
        project_path,
        changed_module
    )

    selected_modules = [changed_module] + impacted_modules

    selected_test_files = []

    for module in selected_modules:

        module_name = module.split(".")[-1]
        test_file = TEST_MAPPING.get(module_name)

        if test_file and test_file in all_test_files:

            if test_file not in selected_test_files:
                selected_test_files.append(test_file)

    if not selected_test_files:
        raise ValueError(
            "TraceMap did not select any matching test files."
        )

    full_paths = [
        os.path.join(tests_dir, file)
        for file in all_test_files
    ]

    selected_paths = [
        os.path.join(tests_dir, file)
        for file in selected_test_files
    ]

    print("\nRunning Warm-up Tests...")

    run_pytest(project_path, full_paths)
    run_pytest(project_path, selected_paths)

    full_times = []
    selected_times = []

    full_result = None
    selected_result = None

    print(
        f"\nStarting {REPEATED_RUNS} Repeated Experiments..."
    )

    for iteration in range(REPEATED_RUNS):

        print(
            f"\nExperiment {iteration + 1}/{REPEATED_RUNS}"
        )

        # Alternate execution order to reduce order bias.
        if iteration % 2 == 0:

            full_result = run_pytest(
                project_path,
                full_paths
            )

            selected_result = run_pytest(
                project_path,
                selected_paths
            )

        else:

            selected_result = run_pytest(
                project_path,
                selected_paths
            )

            full_result = run_pytest(
                project_path,
                full_paths
            )

        full_times.append(
            full_result["execution_time"]
        )

        selected_times.append(
            selected_result["execution_time"]
        )

        print(
            "Full Suite Time:",
            full_result["execution_time"]
        )

        print(
            "Selected Test Time:",
            selected_result["execution_time"]
        )

    full_count = (
        full_result["passed"]
        + full_result["failed"]
        + full_result["errors"]
        + full_result["skipped"]
    )

    selected_count = (
        selected_result["passed"]
        + selected_result["failed"]
        + selected_result["errors"]
        + selected_result["skipped"]
    )

    test_reduction = (
        (full_count - selected_count) / full_count * 100
        if full_count else 0
    )

    full_average = statistics.mean(full_times)
    selected_average = statistics.mean(selected_times)

    full_median = statistics.median(full_times)
    selected_median = statistics.median(selected_times)

    time_saving = (
        (full_average - selected_average)
        / full_average * 100
        if full_average else 0
    )

    results = {
        "Changed Module": changed_module,
        "Impacted Modules": len(impacted_modules),
        "Full Tests": full_count,
        "Selected Tests": selected_count,
        "Test Reduction (%)": round(test_reduction, 2),
        "Full Execution Time": round(full_average, 3),
        "Selected Execution Time": round(selected_average, 3),
        "Time Saving (%)": round(time_saving, 2),
        "Full Average Time": round(full_average, 3),
        "Selected Average Time": round(selected_average, 3),
        "Full Median Time": round(full_median, 3),
        "Selected Median Time": round(selected_median, 3),
        "Repeated Runs": REPEATED_RUNS,
        "Full Passed": full_result["passed"],
        "Selected Passed": selected_result["passed"],
        "Full Failed": full_result["failed"],
        "Selected Failed": selected_result["failed"],
        "Full Errors": full_result["errors"],
        "Selected Errors": selected_result["errors"]
    }

    output_dir = os.path.dirname(
        os.path.abspath(__file__)
    )

    csv_path = os.path.join(
        output_dir,
        "test_selection_repeated_results.csv"
    )

    file_exists = os.path.isfile(csv_path)

    with open(
        csv_path,
        "a",
        newline="",
        encoding="utf-8"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=results.keys()
        )

        if not file_exists:
            writer.writeheader()

        writer.writerow(results)

    print("\n" + "=" * 60)
    print("TRACEMAP REPEATED TEST SELECTION EVALUATION")
    print("=" * 60)

    for key, value in results.items():
        print(f"{key}: {value}")

    print("\nSelected Test Files:")

    for file in selected_test_files:
        print(file)

    print("\nFull Execution Times:", full_times)
    print("Selected Execution Times:", selected_times)

    print("\nResults saved to:", csv_path)

    return results


if __name__ == "__main__":

    project_path = input(
        "Enter ItsDangerous project folder path: "
    ).strip().strip('"')

    changed_module = input(
        "Enter changed module "
        "(example: src.itsdangerous.serializer): "
    ).strip()

    evaluate_test_selection(
        project_path,
        changed_module
    )
