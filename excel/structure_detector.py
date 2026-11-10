
import re

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter


# Recognizes NOS codes even when Excel contains spaces
# such as "CON/ N 3601" or "DGT/VSQ/N0101".
NOS_PATTERN = re.compile(
    r"(?:CON|DGT|ICE)/[A-Z0-9]+(?:/[A-Z0-9]+)*",
    re.IGNORECASE
)


ASSESSMENT_PATTERN = re.compile(
    r"^\s*(theory|practical|viva|ojt)\s*"
    r"(?:\(\s*(\d+(?:\.\d+)?)\s*\))?\s*$",
    re.IGNORECASE
)


def normalize_nos(value):
    """
    Normalize NOS codes by removing whitespace before matching.

    Example:
        CON/ N 3601  -> CON/N3601
        CON/N3608    -> CON/N3608
    """

    if not isinstance(value, str):
        return None

    normalized_text = re.sub(r"\s+", "", value).upper()

    match = NOS_PATTERN.search(normalized_text)

    if match:
        return match.group(0).upper()

    return None


def detect_nos_header(worksheet):
    """
    Find the row containing the greatest number of NOS codes.

    This avoids selecting NOS references appearing in the
    assessment title or other introductory information.
    """

    best_row = None
    best_matches = []

    for row in worksheet.iter_rows():

        matches = []

        for cell in row:

            nos_code = normalize_nos(cell.value)

            if nos_code:

                matches.append({
                    "code": nos_code,
                    "column": cell.column
                })

        if len(matches) > len(best_matches):

            best_row = row[0].row
            best_matches = matches

    if not best_matches:

        raise ValueError(
            "Could not find any NOS codes in the Excel workbook."
        )

    # Sort units by their actual Excel column positions.
    best_matches.sort(key=lambda item: item["column"])

    # Prevent duplicate NOS codes from silently overwriting each other.
    codes = [item["code"] for item in best_matches]

    if len(codes) != len(set(codes)):

        raise ValueError(
            "Duplicate NOS codes detected in the Excel header."
        )

    return best_row, best_matches


def detect_assessments(worksheet, nos_header_row, nos_units):
    """
    Detect assessment columns belonging to each NOS.

    Each NOS is limited to the columns before the next NOS.
    This prevents one NOS from accidentally reading the
    assessment headings of another NOS.
    """

    assessment_header_row = nos_header_row + 1

    detected_units = []

    for index, unit in enumerate(nos_units):

        start_column = unit["column"]

        if index + 1 < len(nos_units):

            end_column = (
                nos_units[index + 1]["column"] - 1
            )

        else:

            end_column = worksheet.max_column

        assessments = {}

        for column in range(start_column, end_column + 1):

            cell = worksheet.cell(
                row=assessment_header_row,
                column=column
            )

            if not isinstance(cell.value, str):
                continue

            match = ASSESSMENT_PATTERN.match(cell.value)

            if not match:
                continue

            assessment_type = match.group(1).lower()

            maximum_marks = match.group(2)

            if assessment_type in assessments:

                raise ValueError(
                    f"Duplicate {assessment_type} heading "
                    f"found for NOS {unit['code']}."
                )

            assessments[assessment_type] = {

                "marks_column": column,

                "column_letter": get_column_letter(column),

                "max_marks": (
                    float(maximum_marks)
                    if maximum_marks is not None
                    else None
                )
            }

        if not assessments:

            raise ValueError(
                f"No assessment columns detected for "
                f"NOS {unit['code']}."
            )

        detected_units.append({

            "code": unit["code"],

            "assessments": assessments

        })

    return assessment_header_row, detected_units


def detect_structure(file_path):

    workbook = load_workbook(
        filename=file_path,
        read_only=False,
        data_only=True
    )

    try:

        worksheet = workbook.active

        nos_header_row, nos_units = detect_nos_header(
            worksheet
        )

        assessment_header_row, detected_units = (
            detect_assessments(
                worksheet,
                nos_header_row,
                nos_units
            )
        )

        return {

            "worksheet": worksheet.title,

            "nos_header_row": nos_header_row,

            "assessment_header_row": assessment_header_row,

            "nos_count": len(detected_units),

            "nos_units": detected_units

        }

    finally:

        workbook.close()


def print_structure(structure):

    print("\n========== EXCEL STRUCTURE ==========")

    print(
        f"Worksheet: {structure['worksheet']}"
    )

    print(
        f"NOS Header Row: {structure['nos_header_row']}"
    )

    print(
        f"Assessment Header Row: "
        f"{structure['assessment_header_row']}"
    )

    print(
        f"Total NOS Units: {structure['nos_count']}"
    )

    for unit in structure["nos_units"]:

        print(f"\nNOS: {unit['code']}")

        for assessment_type, details in (
            unit["assessments"].items()
        ):

            print(
                f"  {assessment_type.title():10} "
                f"| Column: {details['column_letter']:3} "
                f"| Maximum Marks: {details['max_marks']}"
            )

    print("\n====================================\n")
