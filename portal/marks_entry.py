
import re
import time


ASSESSMENT_INPUTS = {
    "theory": {
        "marks_fields": ["compTheory", "eleTheory"],
        "max_field": "theoryTotal"
    },
    "practical": {
        "marks_fields": ["compPractical", "elePractical"],
        "max_field": "pracTotal"
    },
    "viva": {
        "marks_fields": ["compViva", "eleViva"],
        "max_field": "vivaTotal"
    },
    "ojt": {
        "marks_fields": ["compOjt", "eleOjt"],
        "max_field": "ojtTotal"
    }
}


# Supports:
# NOSCode: CON/N3601
# Elective CON/N3602(Core)
NOS_PATTERN = re.compile(
    r"(?:NOSCode\s*:\s*)?"
    r"((?:CON|DGT|ICE)/[A-Z0-9]+(?:/[A-Z0-9]+)*)",
    re.IGNORECASE
)


def read_number(value):

    if value is None or str(value).strip() == "":
        return None

    try:
        return float(value)

    except (ValueError, TypeError):
        return None


def find_nos_row(page, nos_code):

    rows = page.locator("tr")

    matching_rows = []

    for index in range(rows.count()):

        row = rows.nth(index)

        row_text = row.inner_text()

        match = NOS_PATTERN.search(row_text)

        if not match:
            continue

        detected_code = match.group(1).upper()

        if detected_code == nos_code.upper():
            matching_rows.append(row)

    if len(matching_rows) != 1:

        raise RuntimeError(
            f"Expected one portal row for {nos_code}. "
            f"Found {len(matching_rows)}."
        )

    return matching_rows[0]


def get_unique_visible_input(row, field_names, description):

    visible_inputs = []

    for field_name in field_names:

        locator = row.locator(
            f'input[name="{field_name}"]'
        )

        for index in range(locator.count()):

            field = locator.nth(index)

            if field.is_visible():
                visible_inputs.append(field)

    if len(visible_inputs) != 1:

        raise RuntimeError(
            f"Expected one visible input for {description}. "
            f"Found {len(visible_inputs)}."
        )

    return visible_inputs[0]


def get_verified_maximum(
    row,
    field_name,
    description,
    expected_maximum
):

    locator = row.locator(
        f'input[name="{field_name}"]'
    )

    matching_inputs = []

    for index in range(locator.count()):

        field = locator.nth(index)

        if not field.is_visible():
            continue

        actual = read_number(field.input_value())

        if actual == expected_maximum:
            matching_inputs.append(field)

    if len(matching_inputs) != 1:

        raise RuntimeError(
            f"Could not uniquely verify {description}. "
            f"Expected maximum: {expected_maximum}."
        )

    return expected_maximum


def prepare_marks(page, candidate, portal_structure):

    if candidate.get("status") != "PRESENT":

        raise RuntimeError(
            "Only PRESENT candidates can proceed."
        )

    portal_units = {
        unit["code"]: unit
        for unit in portal_structure["nos_units"]
    }

    excel_marks = candidate["marks"]

    if set(excel_marks) != set(portal_units):

        raise RuntimeError(
            "Excel and portal NOS codes do not match."
        )

    prepared_fields = []

    for nos_code, assessments in excel_marks.items():

        row = find_nos_row(page, nos_code)

        portal_assessments = portal_units[
            nos_code
        ]["assessments"]

        assessment_types = dict(assessments)

        # Add OJT zero even when absent from Excel.
        if "ojt" in portal_assessments:

            if portal_assessments["ojt"]["max_marks"] != 0:

                raise RuntimeError(
                    f"OJT maximum is not zero for {nos_code}."
                )

            assessment_types["ojt"] = 0.0

        # Add zero-maximum Viva even when absent from Excel.
        if "viva" in portal_assessments:

            if portal_assessments["viva"]["max_marks"] == 0:

                assessment_types["viva"] = 0.0

        for assessment_type, obtained_marks in assessment_types.items():

            if assessment_type not in ASSESSMENT_INPUTS:

                raise RuntimeError(
                    f"Unknown assessment: {assessment_type}"
                )

            if assessment_type not in portal_assessments:

                raise RuntimeError(
                    f"Portal assessment missing: "
                    f"{nos_code} - {assessment_type}"
                )

            portal_maximum = portal_assessments[
                assessment_type
            ]["max_marks"]

            if portal_maximum is None:

                raise RuntimeError(
                    f"Unknown maximum for "
                    f"{nos_code} - {assessment_type}"
                )

            # OJT must always be zero.
            if assessment_type == "ojt":

                if portal_maximum != 0 or obtained_marks != 0:

                    raise RuntimeError(
                        f"OJT validation failed for {nos_code}."
                    )

            # Zero-maximum Viva must be zero.
            elif assessment_type == "viva" and portal_maximum == 0:

                obtained_marks = 0.0

            else:

                if obtained_marks is None:

                    raise RuntimeError(
                        f"Missing marks: "
                        f"{nos_code} - {assessment_type}"
                    )

                if obtained_marks < 0 or obtained_marks > portal_maximum:

                    raise RuntimeError(
                        f"Marks outside permitted range: "
                        f"{nos_code} - {assessment_type}"
                    )

            details = ASSESSMENT_INPUTS[assessment_type]

            marks_input = get_unique_visible_input(
                row,
                details["marks_fields"],
                f"{nos_code} {assessment_type}"
            )

            if not marks_input.is_enabled():

                raise RuntimeError(
                    f"Input disabled: {nos_code} - {assessment_type}"
                )

            get_verified_maximum(
                row,
                details["max_field"],
                f"{nos_code} {assessment_type}",
                portal_maximum
            )

            current_value = marks_input.input_value().strip()

            force_zero = (
                assessment_type in ("viva", "ojt")
                and portal_maximum == 0
            )

            if force_zero:

                if current_value != "":

                    if read_number(current_value) != 0:

                        raise RuntimeError(
                            f"Existing non-zero value in "
                            f"{nos_code} - {assessment_type}"
                        )

                action = "fill"

            elif current_value != "":

                if read_number(current_value) != obtained_marks:

                    raise RuntimeError(
                        f"Existing marks differ from Excel: "
                        f"{nos_code} - {assessment_type}"
                    )

                action = "tab_only"

            else:

                action = "fill"

            prepared_fields.append({
                "nos_code": nos_code,
                "assessment_type": assessment_type,
                "marks": obtained_marks,
                "maximum": portal_maximum,
                "action": action,
                "locator": marks_input
            })

    return prepared_fields


def print_marks_preview(prepared_fields):

    print("\n========== MARKS ENTRY PREVIEW ==========")

    for item in prepared_fields:

        action = (
            "Enter marks"
            if item["action"] == "fill"
            else "Retain existing marks"
        )

        print(
            f"{item['nos_code']} | "
            f"{item['assessment_type'].title()} | "
            f"Marks: {item['marks']} | "
            f"Maximum: {item['maximum']} | "
            f"Action: {action} + TAB later"
        )

    print("-----------------------------------------")
    print("Total fields:", len(prepared_fields))
    print("Zero-maximum Viva: 0")
    print("Zero-maximum OJT: 0")
    print("All marks in a NOS will be filled before TAB processing.")
    print("TAB will be pressed through every assessment field.")
    print("Save/Submit will NOT be performed.")
    print("=========================================")


def fill_marks(prepared_fields):

    # Pre-check every field before making any changes.
    for item in prepared_fields:

        locator = item["locator"]

        if not locator.is_visible() or not locator.is_enabled():

            raise RuntimeError(
                f"Field is no longer editable: "
                f"{item['nos_code']} - {item['assessment_type']}"
            )

        current_value = locator.input_value().strip()

        if item["action"] == "tab_only":

            if read_number(current_value) != item["marks"]:

                raise RuntimeError(
                    "Existing marks changed after preview."
                )

        elif item["assessment_type"] in ("viva", "ojt"):

            if current_value != "" and read_number(current_value) != 0:

                raise RuntimeError(
                    "Zero-maximum field contains a non-zero value."
                )

        elif current_value != "":

            raise RuntimeError(
                "A field that was empty during preview is no longer empty."
            )

    # Group fields by NOS while preserving their original order.
    nos_groups = {}

    for item in prepared_fields:

        nos_code = item["nos_code"]

        if nos_code not in nos_groups:
            nos_groups[nos_code] = []

        nos_groups[nos_code].append(item)

    print("\nStarting marks processing...")

    processed_count = 0

    for nos_code, fields in nos_groups.items():

        print(f"\n========== {nos_code} ==========")

        # PHASE 1: Fill all marks in this NOS section.
        print("Phase 1: Filling marks...")

        for item in fields:

            locator = item["locator"]

            if item["action"] == "fill":

                locator.fill(str(item["marks"]))

                action_text = "Marks entered"

            else:

                action_text = "Existing marks retained"

            print(
                f"{item['assessment_type'].title()} | "
                f"{item['marks']} | {action_text}"
            )

        # PHASE 2: Press TAB through every field in this NOS section.
        print("Phase 2: Pressing TAB through assessment fields...")

        for item in fields:

            locator = item["locator"]

            locator.press("Tab")

            # Allow SIDH to process the blur event.
            time.sleep(0.3)

            processed_count += 1

            print(
                f"{item['assessment_type'].title()} | "
                f"TAB pressed"
            )

        print(f"Completed processing {nos_code}.")

    print("\n========== PROCESSING COMPLETED ==========")
    print("Fields processed:", processed_count)
    print("All marks were filled section by section.")
    print("TAB was pressed after filling each NOS section.")
    print("Please inspect the portal for remaining red messages.")
    print("Verify calculated totals manually.")
    print("Save/Submit has NOT been performed.")
    print("==========================================")
