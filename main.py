"""Main workflow for SIDH marks-entry automation.

Only the currently visible/active Chrome tab is inspected for a candidate.
The automation fills marks only; it never saves or submits the portal form.
"""

import time

from gui.app import run_gui
from verification.candidate_matcher import (
    match_candidate,
    extract_portal_candidate_id,
)
from browser.browser_connection import (
    connect_to_chrome,
    disconnect_from_chrome,
)
from portal.page_inspector import inspect_marks_page
from portal.marks_entry import (
    prepare_marks,
    print_marks_preview,
    fill_marks,
)
from verification.field_validator import (
    validate_portal_structure,
    print_validation_report,
)


POLL_INTERVAL = 0.75
STABLE_CHECKS_REQUIRED = 2


def send_status(log_callback, message):
    """Send a safe progress message to the GUI and console."""
    if log_callback is not None:
        log_callback(message)
    print(message)


def ensure_browser_connected(browser):
    """Raise promptly if Chrome has closed or the CDP connection is lost."""
    try:
        if browser is None or not browser.is_connected():
            raise ConnectionError
        # Accessing contexts also detects a dead CDP connection in many cases.
        _ = browser.contexts
    except Exception as error:
        raise RuntimeError(
            "Chrome session disconnected. Reopen the SIDH Automation Chrome "
            "window and start automation again."
        ) from error


def is_active_visible_tab(page):
    """Return True only for a visible Chrome tab, preferring the focused tab.

    document.visibilityState excludes background tabs. document.hasFocus is
    used as an additional signal when the Chrome window itself has focus.
    """
    try:
        if page.is_closed():
            return False
        state = page.evaluate(
            """() => ({
                visible: document.visibilityState === 'visible',
                focused: document.hasFocus()
            })"""
        )
        return bool(state.get("visible"))
    except Exception:
        return False


def get_active_candidate_page(browser):
    """Inspect only the active/visible tab, never background candidate tabs.

    If multiple Chrome windows have a visible tab, a focused visible tab wins.
    If focus is unavailable, a candidate is accepted only when exactly one
    visible tab contains a candidate ID; ambiguity causes a safe wait.

    Returns:
        (page, candidate_id) or None
    """
    ensure_browser_connected(browser)

    visible_pages = []
    for context in browser.contexts:
        try:
            pages = context.pages
        except Exception as error:
            raise RuntimeError("Unable to read Chrome tabs.") from error

        for page in pages:
            try:
                if page.is_closed():
                    continue
                state = page.evaluate(
                    """() => ({
                        visible: document.visibilityState === 'visible',
                        focused: document.hasFocus()
                    })"""
                )
                if state.get("visible"):
                    visible_pages.append((page, bool(state.get("focused"))))
            except Exception:
                continue

    if not visible_pages:
        return None

    focused_pages = [item for item in visible_pages if item[1]]
    if focused_pages:
        # Normally there is one focused tab. If more than one is reported,
        # do not guess which Chrome window the user intends.
        active_pages = [item[0] for item in focused_pages]
    else:
        active_pages = [item[0] for item in visible_pages]

    candidates_on_active_tabs = []
    for page in active_pages:
        try:
            candidate_id = extract_portal_candidate_id(page)
            if candidate_id:
                candidates_on_active_tabs.append((page, candidate_id))
        except Exception:
            continue

    if len(candidates_on_active_tabs) == 1:
        return candidates_on_active_tabs[0]

    # Multiple visible windows with candidate pages: avoid filling the wrong one.
    return None


def wait_for_candidate(browser, previous_candidate_id=None, log_callback=None):
    """Wait until a new candidate is present on the active visible tab."""
    stable_candidate_id = None
    stable_page = None
    stable_count = 0
    last_notice = 0.0

    send_status(
        log_callback,
        "Waiting for a candidate marks page on the active Chrome tab...",
    )

    while True:
        ensure_browser_connected(browser)
        active_candidate = get_active_candidate_page(browser)

        if active_candidate is None:
            stable_candidate_id = None
            stable_page = None
            stable_count = 0
            now = time.monotonic()
            if now - last_notice >= 10:
                send_status(
                    log_callback,
                    "No candidate marks page detected on the active tab yet.",
                )
                last_notice = now
            time.sleep(POLL_INTERVAL)
            continue

        current_page, current_candidate_id = active_candidate
        current_candidate_id = str(current_candidate_id).strip()

        if not current_candidate_id or current_candidate_id == previous_candidate_id:
            stable_candidate_id = None
            stable_page = None
            stable_count = 0
            time.sleep(POLL_INTERVAL)
            continue

        if current_candidate_id == stable_candidate_id:
            stable_count += 1
            stable_page = current_page
        else:
            stable_candidate_id = current_candidate_id
            stable_page = current_page
            stable_count = 1

        if stable_count >= STABLE_CHECKS_REQUIRED:
            # Confirm it is still the active tab immediately before returning.
            confirm = get_active_candidate_page(browser)
            if confirm and str(confirm[1]).strip() == current_candidate_id:
                send_status(log_callback, "Active candidate marks page detected.")
                return confirm[0], current_candidate_id

            stable_candidate_id = None
            stable_page = None
            stable_count = 0

        time.sleep(POLL_INTERVAL)


def process_candidate(page, candidates, excel_structure, log_callback=None):
    """Inspect, match, validate and fill one candidate."""
    if page.is_closed():
        raise RuntimeError("The active candidate tab was closed before processing.")

    send_status(log_callback, "Inspecting candidate marks section...")
    portal_structure = inspect_marks_page(page)

    if not portal_structure:
        raise RuntimeError(
            "The active tab does not contain a readable SIDH marks section. "
            "Open the candidate's marks section and try again."
        )

    send_status(log_callback, "Validating Excel and SIDH structures...")
    validation_result = validate_portal_structure(
        excel_structure, portal_structure
    )
    print_validation_report(validation_result)

    if not validation_result.get("is_valid"):
        raise RuntimeError("Excel and SIDH marks structures do not match.")

    send_status(log_callback, "Matching candidate with Excel...")
    match_result = match_candidate(page, candidates)
    status = match_result.get("status")

    if status == "NOT_FOUND":
        raise RuntimeError("Candidate was not found in the selected Excel workbook.")
    if status == "DUPLICATE":
        raise RuntimeError("Multiple Excel records matched this candidate.")
    if status in ("REVIEW_REQUIRED", "INVALID_STATUS"):
        raise RuntimeError("Candidate requires manual review.")

    candidate = match_result.get("candidate")
    if candidate is None:
        raise RuntimeError("Candidate matching failed.")

    candidate_id = str(candidate.get("candidate_id", "")).strip().upper()
    if not candidate_id:
        raise RuntimeError("Candidate reference is missing from the Excel match.")

    if status == "SKIP":
        send_status(
            log_callback,
            "Candidate has no marks. Skipping without changing portal fields.",
        )
        return candidate_id, "SKIPPED"

    if status != "MATCHED":
        raise RuntimeError("Unexpected candidate matching status: " + str(status))

    send_status(log_callback, "Candidate matched successfully.")
    send_status(log_callback, "Preparing marks...")
    prepared_fields = prepare_marks(page, candidate, portal_structure)

    print("\nMarks preview:")
    print_marks_preview(prepared_fields)

    if not prepared_fields:
        send_status(log_callback, "No fields need processing.")
        return candidate_id, "COMPLETED"

    # Recheck the page is still open before interacting with form fields.
    if page.is_closed():
        raise RuntimeError("Candidate tab closed before marks could be filled.")

    send_status(log_callback, "Starting automatic marks entry...")
    fill_marks(prepared_fields)
    send_status(
        log_callback,
        "Marks entry completed. Please verify and manually save/submit.",
    )
    return candidate_id, "COMPLETED"


def main(file_path, excel_structure, candidates, log_callback=None):
    """GUI callback: monitor the active Chrome tab and process candidates."""
    send_status(log_callback, "========== SIDH AUTOMATION ==========")

    playwright = None
    browser = None
    processed_candidates = set()
    skipped_candidates = 0

    try:
        if not file_path:
            raise ValueError("No Excel workbook was selected.")
        if not excel_structure or not candidates:
            raise ValueError(
                "Excel data is missing. Please validate the workbook again."
            )

        send_status(log_callback, "Excel data received successfully.")
        send_status(log_callback, "Connecting to Chrome...")
        playwright, browser, _initial_page = connect_to_chrome()

        send_status(log_callback, "Chrome session connected.")
        send_status(
            log_callback,
            "Log in as assessor and open the candidate marks section in the active tab.",
        )

        current_page, last_candidate_id = wait_for_candidate(
            browser, log_callback=log_callback
        )

        while True:
            ensure_browser_connected(browser)
            print("\n" + "=" * 55)
            print("PROCESSING ACTIVE CANDIDATE PAGE")
            print("=" * 55)

            if last_candidate_id in processed_candidates:
                send_status(
                    log_callback,
                    "This candidate was already processed. Switch to the next candidate marks tab.",
                )
            else:
                # Ensure the page is still the active tab before processing.
                active = get_active_candidate_page(browser)
                if not active or str(active[1]).strip() != str(last_candidate_id).strip():
                    send_status(
                        log_callback,
                        "Active tab changed. Waiting for the currently active candidate page.",
                    )
                    current_page, last_candidate_id = wait_for_candidate(
                        browser,
                        previous_candidate_id=None,
                        log_callback=log_callback,
                    )
                    continue

                candidate_id, status = process_candidate(
                    current_page,
                    candidates,
                    excel_structure,
                    log_callback,
                )
                processed_candidates.add(candidate_id)
                if status == "SKIPPED":
                    skipped_candidates += 1
                send_status(log_callback, "Candidate processing status: " + status)

            send_status(
                log_callback,
                "Verify and manually save the current candidate. Switch to the next candidate marks tab when ready.",
            )
            current_page, last_candidate_id = wait_for_candidate(
                browser,
                previous_candidate_id=last_candidate_id,
                log_callback=log_callback,
            )

    except KeyboardInterrupt:
        send_status(log_callback, "Automation stopped by user.")

    except Exception as error:
        print("\nAUTOMATION STOPPED:", str(error))
        send_status(log_callback, "Automation stopped: " + str(error))
        raise

    finally:
        if playwright is not None:
            disconnect_from_chrome(playwright)
            send_status(log_callback, "Chrome connection disconnected.")

        print("\n========== SESSION SUMMARY ==========")
        print("Candidates processed or skipped:", len(processed_candidates))
        print("Candidates skipped without marks:", skipped_candidates)
        print("Save/Submit was never automated.")
        print("=====================================")


if __name__ == "__main__":
    run_gui(start_callback=main)
