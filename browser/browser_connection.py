"""Chrome connection helpers for SIDH Automation.

The automation connects only to the dedicated Chrome instance started with
remote debugging on port 9222. Existing tabs are never navigated or replaced.
"""

import os
import socket
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


DEBUG_PORT = 9222
SIDH_HOME_URL = "https://www.skillindiadigital.gov.in/home"
CHROME_PROFILE_NAME = "SIDH-Automation-Chrome"


def find_chrome():
    """Find the Google Chrome executable on Windows."""
    possible_paths = [
        os.path.join(
            os.environ.get("PROGRAMFILES", ""),
            "Google", "Chrome", "Application", "chrome.exe"
        ),
        os.path.join(
            os.environ.get("PROGRAMFILES(X86)", ""),
            "Google", "Chrome", "Application", "chrome.exe"
        ),
        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Google", "Chrome", "Application", "chrome.exe"
        ),
    ]

    for chrome_path in possible_paths:
        if chrome_path and os.path.isfile(chrome_path):
            return chrome_path

    raise FileNotFoundError(
        "Google Chrome was not found. Please install Google Chrome first."
    )


def get_chrome_profile():
    """Return the dedicated Chrome profile directory."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        local_app_data = os.path.join(
            str(Path.home()), "AppData", "Local"
        )

    profile_path = os.path.join(local_app_data, CHROME_PROFILE_NAME)
    os.makedirs(profile_path, exist_ok=True)
    return profile_path


def is_debug_port_available():
    """Check whether anything is listening on the debugging port."""
    try:
        with socket.create_connection(
            ("127.0.0.1", DEBUG_PORT), timeout=1.5
        ):
            return True
    except OSError:
        return False


def launch_chrome():
    """Launch the dedicated Chrome instance only if port 9222 is unused."""
    if is_debug_port_available():
        print("Chrome debugging port is already open; reusing that session.")
        return

    chrome_path = find_chrome()
    profile_path = get_chrome_profile()
    command = [
        chrome_path,
        f"--remote-debugging-port={DEBUG_PORT}",
        f"--user-data-dir={profile_path}",
        "--no-first-run",
        "--no-default-browser-check",
        "--new-window",
        SIDH_HOME_URL,
    ]

    print("Launching the dedicated SIDH Chrome window...")
    subprocess.Popen(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def wait_for_chrome(timeout=45):
    """Wait until the debugging port becomes available."""
    start_time = time.monotonic()
    while time.monotonic() - start_time < timeout:
        if is_debug_port_available():
            return True
        time.sleep(0.5)

    raise TimeoutError(
        "Chrome did not start. Check Chrome installation and port 9222."
    )


def connect_to_chrome():
    """Connect to Chrome without navigating or changing existing tabs.

    Returns:
        playwright, browser, initial_page
    """
    playwright = sync_playwright().start()

    try:
        launch_chrome()
        wait_for_chrome()

        browser = playwright.chromium.connect_over_cdp(
            f"http://127.0.0.1:{DEBUG_PORT}",
            timeout=15000,
        )

        if not browser.is_connected():
            raise ConnectionError("Chrome CDP connection was not established.")

        contexts = browser.contexts
        if not contexts:
            raise RuntimeError(
                "Chrome connected, but no browser context is available."
            )

        pages = []
        for context in contexts:
            try:
                pages.extend(context.pages)
            except Exception:
                continue

        initial_page = pages[0] if pages else None

        print("Chrome connected successfully.")
        print("Existing tabs were left unchanged.")
        return playwright, browser, initial_page

    except Exception:
        try:
            playwright.stop()
        except Exception:
            pass
        raise


def disconnect_from_chrome(playwright):
    """Disconnect Playwright without intentionally closing Chrome."""
    if playwright is not None:
        try:
            playwright.stop()
            print("Playwright disconnected. Chrome was not closed by automation.")
        except Exception as error:
            print("Playwright disconnect notice:", str(error))
