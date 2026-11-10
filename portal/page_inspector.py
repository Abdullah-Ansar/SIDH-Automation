
import re


# Support both compulsory and elective assessment input names.
ASSESSMENT_FIELDS = {
    "theory": {
        "input_names": ["compTheory", "eleTheory"],
        "max_field": "theoryTotal"
    },
    "practical": {
        "input_names": ["compPractical", "elePractical"],
        "max_field": "pracTotal"
    },
    "viva": {
        "input_names": ["compViva", "eleViva"],
        "max_field": "vivaTotal"
    },
    "ojt": {
        "input_names": ["compOjt", "eleOjt"],
        "max_field": "ojtTotal"
    }
}


# Supports both:
# NOSCode: CON/N3601
# Elective CON/N3602(Core)
NOS_PATTERN = re.compile(
    r"(?:NOSCode\s*:\s*)?"
    r"((?:CON|DGT|ICE)/[A-Z0-9/]+)",
    re.IGNORECASE
)


def read_numeric_value(value):

    if value is None:
        return None

    value = str(value).strip()

    if value == "":
        return None

    try:
        return float(value)

    except (ValueError, TypeError):
        return None


def inspect_marks_page(page):

    print("\n========== SIDH PAGE INSPECTION ==========")

    print("Page title:", page.title())

    rows = page.locator("tr")

    portal_units = []
    detected_codes = set()

    row_count = rows.count()

    for index in range(row_count):

        row = rows.nth(index)

        row_text = row.inner_text()

        match = NOS_PATTERN.search(row_text)

        if not match:
            continue

        nos_code = match.group(1).upper()

        if nos_code in detected_codes:
            continue

        detected_codes.add(nos_code)

        assessments = {}

        for assessment_type, details in ASSESSMENT_FIELDS.items():

            marks_input = None

            # Find either compulsory or elective input.
            for input_name in details["input_names"]:

                locator = row.locator(
                    f'input[name="{input_name}"]'
                )

                if locator.count() > 0:

                    marks_input = locator.first
                    break

            # No assessment input found in this NOS row.
            if marks_input is None:
                continue

            # Ignore disabled assessment inputs.
            if marks_input.is_disabled():
                continue

            max_input = row.locator(
                f'input[name="{details["max_field"]}"]'
            )

            maximum_marks = None

            if max_input.count() > 0:

                maximum_marks = read_numeric_value(
                    max_input.first.input_value()
                )

            assessments[assessment_type] = {
                "max_marks": maximum_marks
            }

        portal_units.append({
            "code": nos_code,
            "assessments": assessments
        })

    print("\nDetected NOS units:", len(portal_units))

    for nos in portal_units:

        print(f"\nNOS: {nos['code']}")

        if not nos["assessments"]:
            print("  No enabled assessment fields detected.")
            continue

        for assessment_type, details in nos["assessments"].items():

            print(
                f"  {assessment_type.title():12} | "
                f"Maximum Marks: {details['max_marks']}"
            )

    print("\n==========================================")

    return {
        "nos_units": portal_units
    }


def inspect_candidate_identifiers(page):

    """
    Inspect possible candidate identifier fields.

    Prints field attributes only.
    Does not print input values.
    """

    print("\n========== CANDIDATE FIELD DIAGNOSTIC ==========")

    inputs = page.locator("input")

    input_count = inputs.count()

    print("\nInput fields found:", input_count)

    for index in range(input_count):

        field = inputs.nth(index)

        field_name = field.get_attribute("name")
        field_id = field.get_attribute("id")
        placeholder = field.get_attribute("placeholder")
        field_type = field.get_attribute("type")

        print({
            "name": field_name,
            "id": field_id,
            "placeholder": placeholder,
            "type": field_type
        })

    print("\nPossible candidate labels:")

    keywords = [
        "candidate",
        "registration",
        "enrollment",
        "application",
        "roll number",
        "reference"
    ]

    page_text = page.locator("body").inner_text()

    for line in page_text.splitlines():

        clean_line = line.strip()

        if any(word in clean_line.lower() for word in keywords):

            # Do not print candidate personal information.
            label = clean_line.split(":", 1)[0].strip()

            if label:
                print("-", label)

    print("\n===============================================")


def inspect_candidate_label_structure(page):

    """
    Find the smallest HTML elements containing
    the candidate label without printing personal data.
    """

    print("\n========== CANDIDATE LABEL STRUCTURE ==========")

    elements = page.locator("body *")

    matching_elements = []

    keywords = [
        "Candidate ID",
        "Batch ID"
    ]

    element_count = elements.count()

    for index in range(element_count):

        element = elements.nth(index)

        try:

            text = element.inner_text(timeout=500).strip()

            if not text:
                continue

            if not any(
                keyword.lower() in text.lower()
                for keyword in keywords
            ):
                continue

            matching_elements.append({
                "element": element,
                "text_length": len(text)
            })

        except Exception:
            continue

    if not matching_elements:

        print("Candidate label element not identified.")

    else:

        minimum_length = min(
            item["text_length"]
            for item in matching_elements
        )

        smallest_elements = [
            item for item in matching_elements
            if item["text_length"] == minimum_length
        ]

        print(
            "Smallest matching elements:",
            len(smallest_elements)
        )

        for item in smallest_elements[:5]:

            element = item["element"]

            print({
                "tag": element.evaluate("(el) => el.tagName"),
                "id": element.get_attribute("id"),
                "class": element.get_attribute("class"),
                "text_length": item["text_length"]
            })

    print("==============================================")
