import os
import sys
import time
import threading
import webbrowser

from streamlit.web import cli as stcli

def open_browser():
    time.sleep(3)
    webbrowser.open("http://localhost:8501")

if __name__ == "__main__":

    if getattr(sys, "frozen", False):
        app_path = sys._MEIPASS
    else:
        app_path = os.path.dirname(
            os.path.abspath(__file__)
        )

    os.chdir(app_path)

    threading.Thread(
        target=open_browser,
        daemon=True
    ).start()

    sys.argv = [
        "streamlit",
        "run",
        os.path.join(app_path, "main.py"),
        "--server.headless=true"
    ]

    stcli.main()