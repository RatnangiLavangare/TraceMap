# TraceMap
🌐 **Live Website:** [Open TraceMap](https://ratnangilavangare.github.io/TraceMap/)

---
## Dynamic Software Change Impact and Risk Analysis System

TraceMap is a Python-based web application designed to analyze software dependencies, identify potentially affected modules after a code change, calculate risk scores, and prioritize software testing.

The system aims to support efficient regression testing by helping developers identify which modules should be tested first after a software modification.

## Key Features

- **Python File Scanner:** Extracts functions and import statements from Python files.
- **Dependency Analyzer:** Identifies relationships between internal project modules.
- **Change Impact Analysis:** Detects directly and transitively affected modules.
- **Risk Score Calculation:** Assigns risk scores based on impact, dependencies, and degree centrality.
- **Testing Priority:** Classifies modules into P1, P2, and P3 testing priorities.
- **Dependency Visualization:** Displays software dependencies through an interactive graph.
- **Scalability Evaluation:** Measures analysis performance on projects of different sizes.
- **Real-World Evaluation:** Evaluates the system using the ItsDangerous Python project.
- **Test Selection Evaluation:** Compares full test execution with selected test execution.
- **Mutation Testing:** Evaluates test effectiveness using seeded code mutations.

## System Workflow

1. Scan the Python project.
2. Extract module dependencies.
3. Select the changed module.
4. Identify affected modules.
5. Calculate risk scores.
6. Generate testing priorities.
7. Visualize dependency relationships.
8. Evaluate testing and system performance.

## Technology Stack

- Python
- Streamlit
- NetworkX
- Pandas
- Plotly
- Matplotlib
- Pytest
- Mutmut

## Project Structure

```text
TraceMap/
│
├── analyzer/
│   ├── file_scanner.py
│   ├── dependency_analyzer.py
│   └── change_impact.py
│
├── core/
│   └── testing_priority.py
│
├── risk_engine/
│   └── risk_calculator.py
│
├── dashboard/
│   ├── graph_visualizer.py
│   └── research_dashboard.py
│
├── evaluation/
│   ├── experimental_evaluation.py
│   ├── real_world_evaluation.py
│   ├── scalability_evaluation.py
│   ├── test_selection_evaluation.py
│   ├── test_selection_dashboard.py
│   └── mutation_evaluation.py
│
├── tests/
│
├── main.py
├── requirements.txt
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/RatnangiLavangare/TraceMap.git
```

### 2. Open the Project Folder

```bash
cd TraceMap
```

### 3. Create a Virtual Environment

```bash
py -3.13 -m venv .venv
```

### 4. Install Dependencies

```bash
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 5. Run the Application

```bash
.venv\Scripts\python.exe -m streamlit run main.py
```

The application will open in your web browser.

## Experimental Evaluation

TraceMap includes multiple evaluation modules:

- Scalability testing using synthetic dependency graphs.
- Real-world analysis using the ItsDangerous Python project.
- Repeated test-selection experiments.
- Baseline ranking comparison.
- Mutation testing to assess test-suite effectiveness.

Mutation testing results from the current ItsDangerous experiment:

| Metric | Result |
|---|---:|
| Total Mutants | 545 |
| Killed | 416 |
| Survived | 120 |
| Timeout | 3 |
| No Tests | 6 |
| Mutation Score | 77.18% |

The mutation score is calculated as:

`Killed / (Killed + Survived + Timeout) × 100`

Mutants with no tests are excluded. These results represent the current experiment and are not a general guarantee of defect detection.

## Research Scope and Limitations

TraceMap currently focuses on Python projects and import-based dependency analysis. Risk scores use heuristic weights and thresholds. Test selection uses a file-level mapping and is not yet coverage-aware.

Further work can explore more advanced dependency resolution, coverage-based test selection, and evaluation across additional real-world projects.

## Project Information

**Project Name:** TraceMap  
**Project Type:** Dynamic Web Application  
**Domain:** Software Engineering and Software Testing  
**Language:** Python


