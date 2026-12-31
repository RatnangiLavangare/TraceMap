import streamlit as st
import os
import io
import tempfile
import zipfile
import shutil
import time
import pandas as pd

from supabase import create_client
from supabase_auth import SyncMemoryStorage
from supabase_auth._sync.storage import SyncSupportedStorage
from supabase.lib.client_options import SyncClientOptions
from streamlit_cookies_controller import CookieController

from analyzer.dependency_analyzer import analyze_dependencies
from analyzer.change_impact import analyze_change_impact
from risk_engine.risk_calculator import calculate_risk
from core.testing_priority import calculate_testing_priority
from dashboard.graph_visualizer import create_dependency_graph


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="TraceMap",
    page_icon="🔍",
    layout="wide"
)

EXCLUDED_DIRS = {
    ".venv", "__pycache__", ".git", ".pytest_cache",
    "venv", "env", "node_modules"
}

APP_URL = st.secrets.get(
    "APP_URL",
    "https://tracemap-by-ratnangi.streamlit.app"
).rstrip("/")


# --------------------------------------------------
# AUTHENTICATION COOKIE STORAGE
# --------------------------------------------------

cookie_controller = CookieController(
    key="tracemap_auth_cookies"
)


class TraceMapAuthStorage(SyncSupportedStorage):
    """Persist Supabase PKCE verifier across Streamlit reruns and OAuth redirect."""

    def __init__(self, cookie_storage):
        self.cookie_storage = cookie_storage
        self.memory_storage = SyncMemoryStorage()

    @staticmethod
    def is_pkce_key(key):
        # Supabase stores the PKCE verifier under <storage-key>-code-verifier.
        return str(key).endswith("-code-verifier")

    def get_item(self, key):
        if not self.is_pkce_key(key):
            return self.memory_storage.get_item(key)

        # First use the current Streamlit session copy, if available.
        session_key = f"_tm_pkce_{key}"
        try:
            value = st.session_state.get(session_key)
            if value:
                return value
        except Exception:
            pass

        # After the OAuth redirect, ask the browser component for its current cookies.
        try:
            self.cookie_storage.refresh()
        except Exception:
            pass

        try:
            all_cookies = self.cookie_storage.getAll() or {}
            value = all_cookies.get(key)
            if value:
                st.session_state[session_key] = value
                return value
        except Exception:
            pass

        try:
            value = self.cookie_storage.get(key)
            if value:
                st.session_state[session_key] = value
                return value
        except Exception:
            pass

        return None

    def set_item(self, key, value):
        if not self.is_pkce_key(key):
            self.memory_storage.set_item(key, value)
            return

        # Keep the verifier through Streamlit reruns and persist it in the browser.
        try:
            st.session_state[f"_tm_pkce_{key}"] = value
        except Exception:
            pass

        try:
            self.cookie_storage.set(
                name=key,
                value=value,
                path="/",
                max_age=600,
                secure=APP_URL.startswith("https://"),
                same_site="lax",
            )
        except TypeError:
            # Compatibility with CookieController versions accepting positional args.
            self.cookie_storage.set(key, value)

    def remove_item(self, key):
        if not self.is_pkce_key(key):
            self.memory_storage.remove_item(key)
            return

        try:
            st.session_state.pop(f"_tm_pkce_{key}", None)
        except Exception:
            pass

        try:
            self.cookie_storage.remove(
                name=key,
                path="/",
                secure=APP_URL.startswith("https://"),
                same_site="lax",
            )
        except TypeError:
            try:
                self.cookie_storage.remove(key)
            except Exception:
                pass
        except Exception:
            pass


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def get_python_files(project_folder):

    python_files = []

    for root, dirs, files in os.walk(project_folder):

        dirs[:] = [
            folder for folder in dirs
            if folder not in EXCLUDED_DIRS
        ]

        for file in files:

            if file.endswith(".py"):

                file_path = os.path.join(root, file)

                relative_path = os.path.relpath(
                    file_path,
                    project_folder
                ).replace("\\", "/")

                python_files.append(relative_path)

    return sorted(python_files)


def extract_uploaded_project(uploaded_file):

    temp_folder = tempfile.mkdtemp(
        prefix="tracemap_upload_"
    )

    try:

        file_name = uploaded_file.name.lower()

        if file_name.endswith(".py"):

            safe_name = os.path.basename(
                uploaded_file.name
            )

            file_path = os.path.join(
                temp_folder,
                safe_name
            )

            with open(file_path, "wb") as file:
                file.write(uploaded_file.getvalue())

            return temp_folder, 1

        elif file_name.endswith(".zip"):

            zip_data = uploaded_file.getvalue()
            extracted_size = 0
            python_file_count = 0

            with zipfile.ZipFile(
                io.BytesIO(zip_data),
                "r"
            ) as zip_ref:

                members = zip_ref.infolist()

                file_members = [
                    member
                    for member in members
                    if not member.is_dir()
                ]

                if not file_members:
                    raise ValueError(
                        "The ZIP file is empty."
                    )

                first_parts = []
                has_root_level_file = False

                for member in file_members:

                    normalized_name = (
                        member.filename.replace("\\", "/")
                    )

                    parts = normalized_name.split("/")

                    if len(parts) == 1:
                        has_root_level_file = True

                    first_parts.append(parts[0])

                common_root = None

                if (
                    len(set(first_parts)) == 1
                    and not has_root_level_file
                ):
                    common_root = first_parts[0]

                for member in file_members:

                    normalized_name = (
                        member.filename.replace("\\", "/")
                    )

                    parts = normalized_name.split("/")

                    if (
                        normalized_name.startswith("/")
                        or ".." in parts
                        or (parts and ":" in parts[0])
                        or not normalized_name
                    ):
                        raise ValueError(
                            "ZIP contains an unsafe file path."
                        )

                    file_mode = (
                        member.external_attr >> 16
                    ) & 0o170000

                    if file_mode == 0o120000:
                        raise ValueError(
                            "ZIP contains a symbolic link."
                        )

                    extracted_size += member.file_size

                    if extracted_size > 500 * 1024 * 1024:
                        raise ValueError(
                            "Extracted project exceeds 500 MB."
                        )

                    if member.file_size > 200 * 1024 * 1024:
                        raise ValueError(
                            "A file inside ZIP exceeds 200 MB."
                        )

                    if common_root:

                        if parts[0] != common_root:
                            raise ValueError(
                                "Invalid ZIP project structure."
                            )

                        parts = parts[1:]

                    if not parts:
                        continue

                    relative_path = os.path.join(*parts)

                    destination = os.path.realpath(
                        os.path.join(
                            temp_folder,
                            relative_path
                        )
                    )

                    if os.path.commonpath([
                        os.path.realpath(temp_folder),
                        destination
                    ]) != os.path.realpath(temp_folder):

                        raise ValueError(
                            "ZIP contains an unsafe file path."
                        )

                    os.makedirs(
                        os.path.dirname(destination),
                        exist_ok=True
                    )

                    with zip_ref.open(member) as source:
                        with open(destination, "wb") as target:
                            shutil.copyfileobj(
                                source,
                                target
                            )

                    if relative_path.lower().endswith(".py"):
                        python_file_count += 1

                if python_file_count == 0:
                    raise ValueError(
                        "No Python files found inside ZIP."
                    )

            return temp_folder, python_file_count

        else:
            raise ValueError(
                "Only .py and .zip files are supported."
            )

    except Exception:

        shutil.rmtree(
            temp_folder,
            ignore_errors=True
        )

        raise


# --------------------------------------------------
# REPORT AND COMPARISON HELPERS
# --------------------------------------------------

def build_analysis_pdf(results, project_name):
    """Create a downloadable PDF summary of the latest impact analysis."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=16*mm,
                            leftMargin=16*mm, topMargin=16*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    story = [Paragraph("TraceMap – Change Impact and Risk Report", styles["Title"]),
             Spacer(1, 8), Paragraph(f"Project: {project_name}", styles["Normal"]),
             Paragraph(f"Changed file: {results.get('changed_file', 'N/A')}", styles["Normal"]),
             Spacer(1, 10)]
    impacted = results.get("impacted_files", [])
    story.append(Paragraph(f"Affected files: {len(impacted)}", styles["Heading2"]))
    for name in impacted:
        story.append(Paragraph(str(name).replace("&", "&amp;"), styles["Normal"]))
    story.append(Spacer(1, 10))
    rows = [["File", "Risk Score", "Risk Level", "Direct", "Transitive"]]
    for item in results.get("risk_results", []):
        rows.append([str(item.get("file", "")), str(item.get("risk_score", "")),
                     str(item.get("risk_level", "")), str(item.get("direct_dependents", "")),
                     str(item.get("transitive_dependents", ""))])
    if len(rows) > 1:
        table = Table(rows, repeatRows=1, colWidths=[65*mm, 24*mm, 25*mm, 22*mm, 25*mm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#263746")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F2F5F7")]),
        ]))
        story.extend([Paragraph("Risk Details", styles["Heading2"]), table, Spacer(1, 10)])
    priority_rows = [["File", "Risk Score", "Testing Priority"]]
    for item in results.get("priority_list", []):
        priority_rows.append([str(item.get("file", "")), str(item.get("risk_score", "")),
                              str(item.get("priority", ""))])
    if len(priority_rows) > 1:
        story.extend([Paragraph("Testing Priority", styles["Heading2"]),
                      Table(priority_rows, repeatRows=1)])
    doc.build(story)
    output.seek(0)
    return output.getvalue()


def compare_project_versions(old_path, new_path):
    """Compare Python module and dependency sets from two uploaded versions."""
    old_files = set(get_python_files(old_path))
    new_files = set(get_python_files(new_path))
    old_deps = analyze_dependencies(old_path) or {}
    new_deps = analyze_dependencies(new_path) or {}
    old_edges = {(str(module), str(dep)) for module, deps in old_deps.items() for dep in (deps or [])}
    new_edges = {(str(module), str(dep)) for module, deps in new_deps.items() for dep in (deps or [])}
    return {
        "added_files": sorted(new_files - old_files),
        "removed_files": sorted(old_files - new_files),
        "added_dependencies": sorted(new_edges - old_edges),
        "removed_dependencies": sorted(old_edges - new_edges),
        "old_count": len(old_files), "new_count": len(new_files)
    }


def measure_scalability(project_path):
    """Measure dependency scan time on progressively larger real file subsets."""
    files = get_python_files(project_path)
    if not files:
        return pd.DataFrame(columns=["Python Modules", "Scan Time (seconds)"])
    sample_sizes = sorted(set([1, min(5, len(files)), min(10, len(files)),
                               min(25, len(files)), len(files)]))
    rows = []
    with tempfile.TemporaryDirectory(prefix="tracemap_scale_") as temp_root:
        for count in sample_sizes:
            subset = os.path.join(temp_root, f"subset_{count}")
            os.makedirs(subset, exist_ok=True)
            for relative in files[:count]:
                source = os.path.join(project_path, relative)
                destination = os.path.join(subset, relative)
                os.makedirs(os.path.dirname(destination), exist_ok=True)
                shutil.copy2(source, destination)
            start = time.perf_counter()
            analyze_dependencies(subset)
            elapsed = time.perf_counter() - start
            rows.append({"Python Modules": count, "Scan Time (seconds)": round(elapsed, 6)})
    return pd.DataFrame(rows)


# --------------------------------------------------
# SUPABASE CONNECTION
# --------------------------------------------------

def get_supabase_client():

    if "_tm_supabase_client" not in st.session_state:

        if "_tm_auth_storage" not in st.session_state:
            st.session_state["_tm_auth_storage"] = TraceMapAuthStorage(
                cookie_controller
            )

        auth_storage = st.session_state["_tm_auth_storage"]

        auth_options = SyncClientOptions(
            flow_type="pkce",
            storage=auth_storage
        )

        st.session_state["_tm_supabase_client"] = (
            create_client(
                st.secrets["SUPABASE_URL"],
                st.secrets["SUPABASE_KEY"],
                options=auth_options
            )
        )

    return st.session_state["_tm_supabase_client"]


def clear_user_workspace():

    for key in [
        "dependencies",
        "scanned_project",
        "impact_results",
        "scalability_results",
        "uploaded_project_path",
        "uploaded_project_name"
    ]:
        st.session_state.pop(key, None)


def set_user_session(auth_response):

    if (
        auth_response
        and auth_response.session
        and auth_response.user
    ):

        st.session_state.tm_access_token = (
            auth_response.session.access_token
        )

        st.session_state.tm_user_id = (
            auth_response.user.id
        )

        st.session_state.tm_user_email = (
            auth_response.user.email
        )

        clear_user_workspace()

        return True

    return False
# --------------------------------------------------
# INITIALIZE SESSION
# --------------------------------------------------

for key in [
    "tm_access_token",
    "tm_user_id",
    "tm_user_email"
]:

    if key not in st.session_state:
        st.session_state[key] = None


try:

    supabase = get_supabase_client()

except Exception as error:

    st.error(
        "Supabase connection could not be initialized. "
        "Check Streamlit Cloud Secrets and Supabase API settings."
    )

    st.caption(str(error))
    st.stop()


# --------------------------------------------------
# GOOGLE OAUTH CALLBACK
# --------------------------------------------------

oauth_error = st.query_params.get(
    "error_description"
)

if oauth_error:

    st.error(
        f"Google Login failed: {oauth_error}"
    )

    st.query_params.clear()
    st.stop()


oauth_code = st.query_params.get("code")

if oauth_code:

    try:

        with st.spinner("Completing Google Login..."):

            # Refresh browser cookies before Supabase reads the PKCE verifier.
            try:
                cookie_controller.refresh()
            except Exception:
                pass

            oauth_response = (
                supabase.auth.exchange_code_for_session({
                    "auth_code": oauth_code
                })
            )

            if set_user_session(oauth_response):

                st.session_state.pop(
                    "tm_google_oauth_url",
                    None
                )

                st.query_params.clear()
                st.rerun()

            else:

                st.error(
                    "Google authentication did not return "
                    "an active session."
                )

                st.stop()

    except Exception as error:

        st.error(
            "Google Login could not be completed. "
            "The PKCE verification value may have expired or was not restored. "
            "Please restart Google Login in the same browser."
        )

        st.caption(str(error))
        st.stop()


# --------------------------------------------------
# LOGIN AND SIGNUP
# --------------------------------------------------

if not st.session_state.tm_access_token:

    st.title("🔍 TraceMap")

    st.subheader(
        "Sign in to your personal workspace"
    )

    login_tab, signup_tab = st.tabs([
        "Login",
        "Sign up"
    ])

    # ----------------------------------------------
    # LOGIN
    # ----------------------------------------------

    with login_tab:

        st.markdown("### Welcome back")

        if st.button(
            "Continue with Google",
            key="google_login",
            type="primary",
            use_container_width=True
        ):

            try:

                st.session_state.pop(
                    "tm_google_oauth_url",
                    None
                )

                oauth_response = (
                    supabase.auth.sign_in_with_oauth({
                        "provider": "google",
                        "options": {
                            "redirect_to": APP_URL,
                            "query_params": {
                                "prompt": "select_account"
                            }
                        }
                    })
                )

                if oauth_response.url:

                    st.session_state[
                        "tm_google_oauth_url"
                    ] = oauth_response.url

                else:

                    st.error(
                        "Google authentication URL "
                        "was not generated."
                    )

            except Exception as error:

                st.error(
                    f"Google Login could not start: {error}"
                )

        google_url = st.session_state.get(
            "tm_google_oauth_url"
        )

        if google_url:

            st.link_button(
                "Continue to Google",
                google_url,
                use_container_width=True
            )

            st.info(
                "Click Continue to Google to choose "
                "your Google account."
            )

        st.divider()

        st.markdown("### Login with Email")

        with st.form("tracemap_login_form"):

            login_email = st.text_input(
                "Email",
                key="login_email"
            )

            login_password = st.text_input(
                "Password",
                type="password",
                key="login_password"
            )

            login_submit = st.form_submit_button(
                "Login",
                type="primary"
            )

        if login_submit:

            try:

                response = (
                    supabase.auth.sign_in_with_password({
                        "email": login_email.strip(),
                        "password": login_password
                    })
                )

                if set_user_session(response):

                    st.session_state.pop(
                        "tm_google_oauth_url",
                        None
                    )

                    st.rerun()

                else:

                    st.error(
                        "Login did not return an active session."
                    )

            except Exception as error:

                st.error(
                    f"Login failed: {error}"
                )

    # ----------------------------------------------
    # SIGNUP
    # ----------------------------------------------

    with signup_tab:

        st.markdown(
            "### Create your TraceMap account"
        )

        with st.form("tracemap_signup_form"):

            signup_email = st.text_input(
                "Email",
                key="signup_email"
            )

            signup_password = st.text_input(
                "Password (minimum 6 characters)",
                type="password",
                key="signup_password"
            )

            signup_confirm = st.text_input(
                "Confirm password",
                type="password",
                key="signup_confirm_password"
            )

            signup_submit = st.form_submit_button(
                "Create account",
                type="primary"
            )

        if signup_submit:

            if signup_password != signup_confirm:

                st.error("Passwords do not match.")

            elif len(signup_password) < 6:

                st.error(
                    "Password must contain at least 6 characters."
                )

            elif not signup_email.strip():

                st.error(
                    "Please enter your email address."
                )

            else:

                try:

                    response = supabase.auth.sign_up({
                        "email": signup_email.strip(),
                        "password": signup_password,
                        "options": {
                            "email_redirect_to": APP_URL
                        }
                    })

                    if set_user_session(response):

                        st.success(
                            "Account created successfully."
                        )

                        st.rerun()

                    else:

                        st.success(
                            "Account created. A verification link "
                            "has been sent to your email. Verify your "
                            "email and then return to Login."
                        )

                except Exception as error:

                    st.error(
                        f"Sign up failed: {error}"
                    )

    st.stop()


# --------------------------------------------------
# USER SESSION AND LOGOUT
# --------------------------------------------------

supabase.postgrest.auth(
    st.session_state.tm_access_token
)

user_id = st.session_state.tm_user_id

with st.sidebar:

    st.caption(
        f"Signed in: {st.session_state.tm_user_email}"
    )

    if st.button(
        "Logout",
        key="tracemap_logout"
    ):

        try:
            supabase.auth.sign_out()
        except Exception:
            pass

        st.session_state.tm_access_token = None
        st.session_state.tm_user_id = None
        st.session_state.tm_user_email = None

        st.session_state.pop(
            "tm_google_oauth_url",
            None
        )

        clear_user_workspace()
        st.rerun()
        # --------------------------------------------------
# APPLICATION HEADER
# --------------------------------------------------

st.title("🔍 TraceMap")

st.subheader(
    "Dynamic Software Change Impact and Risk Analysis"
)

st.write(
    "Understand software dependencies, identify affected "
    "files and prioritize testing after code changes."
)

st.divider()


# --------------------------------------------------
# PROJECT UPLOAD
# --------------------------------------------------

st.sidebar.title("📁 Project")

uploaded_file = st.sidebar.file_uploader(
    "Upload Python Project",
    type=["py", "zip"],
    help="Upload a Python file or complete Python project ZIP."
)

previous_version_file = st.sidebar.file_uploader(
    "Upload Previous Version (optional)",
    type=["py", "zip"],
    help="Upload an earlier project version to compare module and dependency changes."
)

analysis_project_path = None
is_uploaded_project = False
uploaded_python_count = 0

if uploaded_file is not None:

    try:

        analysis_project_path, uploaded_python_count = (
            extract_uploaded_project(uploaded_file)
        )

        is_uploaded_project = True

        st.session_state["uploaded_project_name"] = (
            uploaded_file.name
        )

        st.sidebar.success(
            "Project uploaded successfully!"
        )

        st.sidebar.metric(
            "Python Files",
            uploaded_python_count
        )

    except Exception as error:

        st.sidebar.error(
            f"Upload failed: {error}"
        )

        analysis_project_path = None
        is_uploaded_project = False


if analysis_project_path is None:

    st.info(
        "Welcome to your private TraceMap workspace. "
        "Upload your own .py file or project ZIP from the sidebar "
        "to begin. No application or developer files are scanned."
    )

    st.stop()


project_python_files = get_python_files(
    analysis_project_path
)

if not project_python_files:

    st.warning(
        "No Python files found. Please upload a valid Python project."
    )

    st.stop()


# --------------------------------------------------
# APPLICATION TABS
# --------------------------------------------------

overview_tab, dependency_tab, impact_tab, comparison_tab, history_tab = st.tabs([
    "🏠 Project Overview",
    "🔗 Dependencies",
    "🔍 Change Impact",
    "🆚 Version Comparison",
    "🕘 Analysis History"
])


# --------------------------------------------------
# PROJECT OVERVIEW
# --------------------------------------------------

with overview_tab:

    st.header("Project Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Python Modules",
        len(project_python_files)
    )

    col2.metric(
        "Project Type",
        "Uploaded Project"
    )

    col3.metric(
        "Project Status",
        "Ready"
    )

    st.divider()

    st.subheader("Project Files")

    for file_name in project_python_files:
        st.write("📄", file_name)

    st.info(
        "Select the Dependencies tab to analyze the "
        "relationships between project files."
    )

    st.divider()

    st.subheader("Scalability Analysis")

    st.caption(
        "Measured dependency-scan time for progressively "
        "larger subsets of the uploaded project."
    )

    if st.button(
        "Measure Scan Scalability",
        key="measure_scalability"
    ):

        with st.spinner(
            "Measuring scan time on project subsets..."
        ):

            try:

                st.session_state["scalability_results"] = (
                    measure_scalability(analysis_project_path)
                )

            except Exception as error:

                st.error(
                    f"Scalability measurement failed: {error}"
                )

    scalability_df = st.session_state.get(
        "scalability_results"
    )

    if scalability_df is not None and not scalability_df.empty:

        st.line_chart(
            scalability_df.set_index("Python Modules"),
            y="Scan Time (seconds)"
        )

        st.dataframe(
            scalability_df,
            use_container_width=True,
            hide_index=True
        )


# --------------------------------------------------
# DEPENDENCY ANALYSIS
# --------------------------------------------------

with dependency_tab:

    st.header("Dependency Analysis")

    st.write(
        "Discover how Python modules depend on each other."
    )

    if st.button(
        "Scan Project",
        type="primary",
        key="scan_project"
    ):

        with st.spinner(
            "Analyzing project dependencies..."
        ):

            dependencies = analyze_dependencies(
                analysis_project_path
            )

            st.session_state["dependencies"] = dependencies

            st.session_state["scanned_project"] = (
                uploaded_file.name
            )

    dependencies = st.session_state.get(
        "dependencies"
    )

    if dependencies is not None:

        total_dependencies = sum(
            len(imports)
            for imports in dependencies.values()
        )

        col1, col2 = st.columns(2)

        col1.metric(
            "Python Modules",
            len(dependencies)
        )

        col2.metric(
            "Total Dependencies",
            total_dependencies
        )

        st.subheader("Module Dependencies")

        for module, imports in dependencies.items():

            with st.expander(module):

                if imports:

                    for imported in imports:
                        st.write("→", imported)

                else:
                    st.write("No imports found.")

        st.subheader("Software Dependency Graph")

        graph_figure = create_dependency_graph(
            dependencies
        )

        if graph_figure:

            st.plotly_chart(
                graph_figure,
                use_container_width=True,
                key="dependency_graph"
            )

        else:

            st.info(
                "No dependency relationships available to visualize."
            )

    else:

        st.info(
            "Click Scan Project to analyze the uploaded project."
        )


# --------------------------------------------------
# CHANGE IMPACT ANALYSIS
# --------------------------------------------------

with impact_tab:

    st.header("Change Impact Analysis")

    st.write(
        "Select a changed file to discover directly and "
        "indirectly affected modules."
    )

    changed_file = st.selectbox(
        "Select Changed File",
        project_python_files,
        key="changed_project_file"
    )

    if st.button(
        "Analyze Change Impact",
        type="primary",
        key="analyze_impact"
    ):

        with st.spinner(
            "Analyzing change impact..."
        ):

            impacted_files = analyze_change_impact(
                analysis_project_path,
                changed_file
            )

            dependencies = analyze_dependencies(
                analysis_project_path
            )

            risk_results = calculate_risk(
                impacted_files,
                dependencies
            )

            priority_list = calculate_testing_priority(
                risk_results
            )

            st.session_state["impact_results"] = {
                "changed_file": changed_file,
                "impacted_files": impacted_files,
                "risk_results": risk_results,
                "priority_list": priority_list
            }

    results = st.session_state.get(
        "impact_results"
    )

    if results is not None:

        if results["changed_file"] != changed_file:

            st.info(
                "Select Analyze Change Impact to generate "
                "results for the newly selected file."
            )

        else:

            impacted_files = results["impacted_files"]
            risk_results = results["risk_results"]
            priority_list = results["priority_list"]

            st.divider()

            st.subheader(
                "Impact Analysis Results"
            )

            if impacted_files:

                st.warning(
                    f"{len(impacted_files)} affected files found."
                )

                for file in impacted_files:
                    st.write("⚠️", file)

                st.subheader("Risk Analysis")

                if risk_results:

                    average_score = round(
                        sum(
                            item["risk_score"]
                            for item in risk_results
                        ) / len(risk_results)
                    )

                    max_score = max(
                        item["risk_score"]
                        for item in risk_results
                    )

                    if max_score >= 70:
                        overall_level = "High"

                    elif max_score >= 40:
                        overall_level = "Medium"

                    else:
                        overall_level = "Low"

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Average Risk Score",
                        f"{average_score}/100"
                    )

                    col2.metric(
                        "Overall Risk",
                        overall_level
                    )

                    col3.metric(
                        "Affected Files",
                        len(risk_results)
                    )

                    st.subheader(
                        "Risk-Based Dependency Graph"
                    )

                    dependencies = analyze_dependencies(
                        analysis_project_path
                    )

                    risk_graph = create_dependency_graph(
                        dependencies,
                        risk_results=risk_results
                    )

                    if risk_graph:

                        st.plotly_chart(
                            risk_graph,
                            use_container_width=True,
                            key="risk_dependency_graph"
                        )

                    st.subheader("File Risk Details")

                    risk_df = pd.DataFrame(
                        risk_results
                    )

                    display_columns = [
                        "file",
                        "risk_score",
                        "risk_level",
                        "direct_dependents",
                        "transitive_dependents",
                        "dependency_count"
                    ]

                    available_columns = [
                        column
                        for column in display_columns
                        if column in risk_df.columns
                    ]

                    st.dataframe(
                        risk_df[available_columns],
                        use_container_width=True,
                        hide_index=True
                    )

                    st.subheader("Testing Priority")

                    priority_df = pd.DataFrame(
                        priority_list
                    )

                    st.dataframe(
                        priority_df,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.subheader("Detailed Risk Explanation")

                    st.caption(
                        "Interpretation is based on the risk fields "
                        "returned by the TraceMap risk engine."
                    )

                    for risk_item in risk_results:

                        file_label = risk_item.get(
                            "file",
                            "Unknown file"
                        )

                        score = risk_item.get(
                            "risk_score",
                            0
                        )

                        level = risk_item.get(
                            "risk_level",
                            "Not classified"
                        )

                        direct = risk_item.get(
                            "direct_dependents",
                            0
                        )

                        transitive = risk_item.get(
                            "transitive_dependents",
                            0
                        )

                        dependency_count = risk_item.get(
                            "dependency_count",
                            0
                        )

                        with st.expander(
                            f"{file_label} — {level} risk ({score}/100)"
                        ):

                            st.write(
                                f"**Risk score:** {score}/100"
                            )

                            st.write(
                                f"**Risk level:** {level}"
                            )

                            st.write(
                                f"**Direct dependents:** {direct}"
                            )

                            st.write(
                                f"**Transitive dependents:** {transitive}"
                            )

                            st.write(
                                f"**Dependency count:** {dependency_count}"
                            )

                            if int(score or 0) >= 70:

                                st.warning(
                                    "High risk: prioritize testing this "
                                    "file and its affected modules first "
                                    "(P1 threshold)."
                                )

                            elif int(score or 0) >= 40:

                                st.info(
                                    "Medium risk: schedule testing soon "
                                    "(P2 threshold)."
                                )

                            else:

                                st.success(
                                    "Low risk: normal testing priority "
                                    "(P3 threshold)."
                                )

                    st.subheader("Export Analysis Report")

                    csv_data = risk_df.to_csv(
                        index=False
                    ).encode("utf-8-sig")

                    st.download_button(
                        "Download Risk Details (CSV)",
                        csv_data,
                        file_name="tracemap_risk_report.csv",
                        mime="text/csv",
                        key="download_risk_csv"
                    )

                    try:

                        pdf_data = build_analysis_pdf(
                            results,
                            st.session_state.get(
                                "uploaded_project_name",
                                uploaded_file.name
                            )
                        )

                        st.download_button(
                            "Download Full Analysis Report (PDF)",
                            pdf_data,
                            file_name="tracemap_analysis_report.pdf",
                            mime="application/pdf",
                            key="download_analysis_pdf"
                        )

                    except ImportError:

                        st.warning(
                            "PDF export requires reportlab. "
                            "Add reportlab to requirements.txt "
                            "and redeploy."
                        )

                    except Exception as error:

                        st.error(
                            f"Could not generate PDF report: {error}"
                        )

                else:

                    st.info(
                        "No risk results available for the affected files."
                    )

            else:

                st.success(
                    "No dependent files found for the selected file."
                )
                # --------------------------------------------------
# BEFORE-AND-AFTER PROJECT COMPARISON
# --------------------------------------------------

with comparison_tab:

    st.header("Before vs After Project Comparison")

    st.write(
        "Compare the uploaded current project with an earlier "
        "version to identify added or removed Python files and "
        "dependency relationships."
    )

    if previous_version_file is None:

        st.info(
            "Upload an earlier .py file or project ZIP from "
            "the sidebar to enable version comparison."
        )

    else:

        try:

            previous_path, previous_count = (
                extract_uploaded_project(previous_version_file)
            )

            comparison_results = compare_project_versions(
                previous_path,
                analysis_project_path
            )

            c1, c2 = st.columns(2)

            c1.metric(
                "Previous Python Modules",
                comparison_results["old_count"]
            )

            c2.metric(
                "Current Python Modules",
                comparison_results["new_count"]
            )

            st.subheader("Python File Changes")

            a, b = st.columns(2)

            with a:

                st.markdown("**Added files**")

                st.write(
                    comparison_results["added_files"] or "None"
                )

            with b:

                st.markdown("**Removed files**")

                st.write(
                    comparison_results["removed_files"] or "None"
                )

            st.subheader("Dependency Changes")

            a, b = st.columns(2)

            with a:

                st.markdown(
                    "**Added dependency relationships**"
                )

                st.write(
                    [
                        f"{src} → {dst}"
                        for src, dst
                        in comparison_results["added_dependencies"]
                    ] or "None"
                )

            with b:

                st.markdown(
                    "**Removed dependency relationships**"
                )

                st.write(
                    [
                        f"{src} → {dst}"
                        for src, dst
                        in comparison_results["removed_dependencies"]
                    ] or "None"
                )

            comparison_rows = (
                [
                    {
                        "Change Type": "Added file",
                        "Item": x
                    }
                    for x in comparison_results["added_files"]
                ]
                +
                [
                    {
                        "Change Type": "Removed file",
                        "Item": x
                    }
                    for x in comparison_results["removed_files"]
                ]
                +
                [
                    {
                        "Change Type": "Added dependency",
                        "Item": f"{a} -> {b}"
                    }
                    for a, b in comparison_results["added_dependencies"]
                ]
                +
                [
                    {
                        "Change Type": "Removed dependency",
                        "Item": f"{a} -> {b}"
                    }
                    for a, b in comparison_results["removed_dependencies"]
                ]
            )

            if comparison_rows:

                comparison_df = pd.DataFrame(
                    comparison_rows
                )

                st.download_button(
                    "Download Comparison (CSV)",
                    comparison_df.to_csv(
                        index=False
                    ).encode("utf-8-sig"),
                    "tracemap_version_comparison.csv",
                    "text/csv",
                    key="download_version_comparison"
                )

            else:

                st.success(
                    "No file or dependency differences were detected."
                )

        except Exception as error:

            st.error(
                f"Version comparison failed: {error}"
            )


# --------------------------------------------------
# SAVE ANALYSIS TO HISTORY
# --------------------------------------------------

with impact_tab:

    saved_results = st.session_state.get(
        "impact_results"
    )

    if (
        saved_results is not None
        and saved_results.get("changed_file") == changed_file
    ):

        if st.button(
            "Save Analysis to History",
            key="save_analysis_history"
        ):

            try:

                saved_risks = saved_results.get(
                    "risk_results",
                    []
                )

                if saved_risks:

                    average_saved_score = round(
                        sum(
                            int(item.get("risk_score", 0))
                            for item in saved_risks
                        ) / len(saved_risks)
                    )

                    highest_saved_score = max(
                        int(item.get("risk_score", 0))
                        for item in saved_risks
                    )

                    saved_level = (
                        "High"
                        if highest_saved_score >= 70
                        else "Medium"
                        if highest_saved_score >= 40
                        else "Low"
                    )

                else:

                    average_saved_score = 0
                    saved_level = "Low"

                project_name = st.session_state.get(
                    "uploaded_project_name",
                    uploaded_file.name
                )

                record = {
                    "user_id": user_id,
                    "project_name": project_name,
                    "changed_file": saved_results.get(
                        "changed_file",
                        ""
                    ),
                    "risk_score": average_saved_score,
                    "risk_level": saved_level,
                    "impacted_files": saved_results.get(
                        "impacted_files",
                        []
                    ),
                    "risk_results": saved_risks,
                    "priority_list": saved_results.get(
                        "priority_list",
                        []
                    )
                }

                supabase.table(
                    "analysis_history"
                ).insert(record).execute()

                st.success(
                    "Analysis saved to your history."
                )

            except Exception as error:

                st.error(
                    f"Could not save history: {error}"
                )


# --------------------------------------------------
# USER-SPECIFIC ANALYSIS HISTORY
# --------------------------------------------------

with history_tab:

    st.header("Your Analysis History")

    st.caption(
        "Only records belonging to your signed-in account are shown."
    )

    try:

        history_response = (
            supabase.table("analysis_history")
            .select(
                "id, created_at, project_name, changed_file, "
                "risk_score, risk_level, impacted_files, "
                "risk_results, priority_list"
            )
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )

        history_records = history_response.data or []

        if history_records:

            if st.button(
                "Delete All My History",
                key="delete_all_history",
                type="secondary"
            ):

                supabase.table(
                    "analysis_history"
                ).delete().eq(
                    "user_id",
                    user_id
                ).execute()

                st.success(
                    "Your analysis history has been deleted."
                )

                st.rerun()

            for record in history_records:

                created = str(
                    record.get("created_at", "")
                )

                title = (
                    f"{record.get('project_name') or 'Project'} — "
                    f"{record.get('changed_file') or 'Changed file'} — "
                    f"{created[:19]}"
                )

                with st.expander(title):

                    c1, c2 = st.columns(2)

                    c1.metric(
                        "Risk Score",
                        f"{record.get('risk_score', 0)}/100"
                    )

                    c2.metric(
                        "Risk Level",
                        record.get("risk_level") or "N/A"
                    )

                    st.write("**Impacted files**")

                    st.write(
                        record.get("impacted_files") or []
                    )

                    st.write("**Risk details**")

                    risk_history_df = pd.DataFrame(
                        record.get("risk_results") or []
                    )

                    if not risk_history_df.empty:

                        st.dataframe(
                            risk_history_df,
                            use_container_width=True,
                            hide_index=True
                        )

                    else:

                        st.info(
                            "No risk details available."
                        )

                    st.write("**Testing priority**")

                    priority_history_df = pd.DataFrame(
                        record.get("priority_list") or []
                    )

                    if not priority_history_df.empty:

                        st.dataframe(
                            priority_history_df,
                            use_container_width=True,
                            hide_index=True
                        )

                    else:

                        st.info(
                            "No testing priority data available."
                        )

                    if st.button(
                        "Delete this record",
                        key=f"delete_history_{record['id']}"
                    ):

                        supabase.table(
                            "analysis_history"
                        ).delete().eq(
                            "id",
                            record["id"]
                        ).eq(
                            "user_id",
                            user_id
                        ).execute()

                        st.success(
                            "History record deleted."
                        )

                        st.rerun()

        else:

            st.info(
                "No saved analysis history yet. Run a change-impact "
                "analysis and select Save Analysis to History."
            )

    except Exception as error:

        st.error(
            f"Could not load analysis history: {error}"
        )


# --------------------------------------------------
# APPLICATION FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "TraceMap | Dynamic Software Change Impact "
    "and Risk Analysis System"
)
