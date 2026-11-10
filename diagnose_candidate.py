
import re

from playwright.sync_api import sync_playwright


CANDIDATE_ID_PATTERN = re.compile(
    r"Candidate\s*ID\s*[-:]\s*(CAN_[A-Z0-9]+)",
    re.IGNORECASE
)


def main():
    playwright = sync_playwright().start()

    try:
        print("Connecting to dedicated Chrome...")

        browser = playwright.chromium.connect_over_cdp(
            "http://127.0.0.1:9222"
        )

        context = browser.contexts[0]

        page = None

        for tab in context.pages:
            if "skillindiadigital.gov.in" in tab.url:
                page = tab
                break

        if page is None:
            print("ERROR: SIDH tab not found.")
            return

        print("SIDH tab detected.")

        print("\n========== HEADING DIAGNOSTICS ==========")

        headings = page.locator(
            "h1, h2, h3, h4, h5, h6"
        )

        print("Total headings:", headings.count())

        for index in range(headings.count()):
            heading = headings.nth(index)

            tag = heading.evaluate(
                "(element) => element.tagName"
            )

            class_name = heading.get_attribute("class") or ""
            element_id = heading.get_attribute("id") or ""

            text = heading.inner_text()

            has_candidate_label = (
                "candidate id" in text.lower()
            )

            has_candidate_pattern = bool(
                CANDIDATE_ID_PATTERN.search(text)
            )

            print(f"\nHeading {index + 1}")
            print("Tag:", tag)
            print("Class:", class_name)
            print("Element ID:", element_id)
            print("Contains Candidate ID label:", has_candidate_label)
            print("Matches expected ID format:", has_candidate_pattern)

        print("\n=========================================")
        print("No candidate names or IDs were displayed.")

    except Exception as error:
        print("\nDiagnostic error:", type(error).__name__)
        print(str(error))

    finally:
        playwright.stop()


if __name__ == "__main__":
    main()
