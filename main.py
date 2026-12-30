import streamlit as st
import os
import io
import time
import tempfile
import zipfile
import shutil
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

    def __init__(self, cookie_storage):
        self.cookie_storage = cookie_storage
        self.memory_storage = SyncMemoryStorage()

    def is_pkce_key(self, key):
        return "code-verifier" in key

    def get_item(self, key):
        if self.is_pkce_key(key):
            return self.cookie_storage.get(key)

        return self.memory_storage.get_item(key)

    def set_item(self, key, value):
        if self.is_pkce_key(key):
            self.cookie_storage.set(
                name=key,
                value=value,
                path="/",
                max_age=600,
                secure=APP_URL.startswith("https://"),
                same_site="lax"
            )
        else:
            self.memory_storage.set_item(key, value)

    def remove_item(self, key):
        if self.is_pkce_key(key):
            if self.cookie_storage.get(key) is not None:
                self.cookie_storage.remove(
                    name=key,
                    path="/",
                    secure=APP_URL.startswith("https://"),
                    same_site="lax"
                )
        else:
            self.memory_storage.remove_item(key)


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
# SUPABASE CONNECTION
# --------------------------------------------------

def get_supabase_client():

    if "_tm_supabase_client" not in st.session_state:

        auth_storage = TraceMapAuthStorage(
            cookie_controller
        )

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

            # Read cookies returned by the browser component.
            browser_cookies = cookie_controller.getAll()

            # Allow component data to become available.
            if not browser_cookies:
                time.sleep(1)
                browser_cookies = cookie_controller.getAll()

            browser_cookies = browser_cookies or {}

            verifier_key = (
                "sb-ihtkdewsctgybebcwyus-auth-token-code-verifier"
            )

            verifier = browser_cookies.get(verifier_key)

            if not verifier:

                st.error(
                    "Google login verifier cookie was not found."
                )

                st.warning(
                    "Please return to Login and try Google login again."
                )

                st.stop()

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
            "Please try again."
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

overview_tab, dependency_tab, impact_tab, history_tab = st.tabs([
    "🏠 Project Overview",
    "🔗 Dependencies",
    "🔍 Change Impact",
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

                else:

                    st.info(
                        "No risk results available for the affected files."
                    )

            else:

                st.success(
                    "No dependent files found for the selected file."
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
                        "changed_file", ""
                    ),
                    "risk_score": average_saved_score,
                    "risk_level": saved_level,
                    "impacted_files": saved_results.get(
                        "impacted_files", []
                    ),
                    "risk_results": saved_risks,
                    "priority_list": saved_results.get(
                        "priority_list", []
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