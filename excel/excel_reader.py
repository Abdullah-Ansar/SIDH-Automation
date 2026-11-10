
from openpyxl import load_workbook


CANDIDATE_ID_COLUMN = 2


def is_blank(value):
    return value is None or (
        isinstance(value, str) and value.strip() == ""
    )


def read_candidate_marks(file_path, structure):

    workbook = load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    try:
        worksheet = workbook[structure["worksheet"]]

        candidates = []

        start_row = structure["assessment_header_row"] + 1

        for row_number in range(start_row, worksheet.max_row + 1):

            candidate_id = worksheet.cell(
                row=row_number,
                column=CANDIDATE_ID_COLUMN
            ).value

            if is_blank(candidate_id):
                continue

            marks = {}
            missing_assessments = []
            validation_errors = []
            has_any_entry = False

            for nos in structure["nos_units"]:

                nos_code = nos["code"]
                nos_marks = {}

                for assessment_type, assessment in nos["assessments"].items():

                    column_number = assessment["marks_column"]
                    maximum_marks = assessment["max_marks"]

                    raw_value = worksheet.cell(
                        row=row_number,
                        column=column_number
                    ).value

                    # Special handling for OJT
                    if assessment_type == "ojt":

                        if maximum_marks is None or maximum_marks != 0:

                            validation_errors.append(
                                f"{nos_code} - OJT: "
                                "Maximum marks must be 0"
                            )

                            nos_marks["ojt"] = None
                            continue

                        # OJT maximum is 0, so its mark must be 0.
                        if is_blank(raw_value):

                            nos_marks["ojt"] = 0.0

                        else:
                            has_any_entry = True

                            try:
                                obtained_marks = float(raw_value)

                                if obtained_marks != 0:
                                    validation_errors.append(
                                        f"{nos_code} - OJT: "
                                        "OJT marks must always be 0"
                                    )

                                nos_marks["ojt"] = obtained_marks

                            except (ValueError, TypeError):

                                nos_marks["ojt"] = None

                                validation_errors.append(
                                    f"{nos_code} - OJT: "
                                    "Marks must be numeric"
                                )

                        continue

                    # Normal assessment handling
                    if is_blank(raw_value):

                        nos_marks[assessment_type] = None

                        missing_assessments.append(
                            f"{nos_code} - {assessment_type}"
                        )

                        continue

                    has_any_entry = True

                    try:
                        obtained_marks = float(raw_value)

                    except (ValueError, TypeError):

                        nos_marks[assessment_type] = None

                        validation_errors.append(
                            f"{nos_code} - {assessment_type}: "
                            "Marks must be numeric"
                        )

                        continue

                    nos_marks[assessment_type] = obtained_marks

                    if obtained_marks < 0:

                        validation_errors.append(
                            f"{nos_code} - {assessment_type}: "
                            "Negative marks are not allowed"
                        )

                    if (
                        maximum_marks is not None
                        and obtained_marks > maximum_marks
                    ):

                        validation_errors.append(
                            f"{nos_code} - {assessment_type}: "
                            f"Marks exceed maximum ({maximum_marks})"
                        )

                marks[nos_code] = nos_marks

            # Determine candidate status
            if validation_errors:
                status = "REVIEW_REQUIRED"

            elif not has_any_entry:
                status = "NO_MARKS"

            elif missing_assessments:
                status = "INCOMPLETE"

            else:
                status = "PRESENT"

            candidates.append({
                "candidate_id": str(candidate_id).strip(),
                "candidate_ref": f"ROW_{row_number}",
                "excel_row": row_number,
                "marks": marks,
                "status": status,
                "missing_assessments": missing_assessments,
                "validation_errors": validation_errors
            })

        return candidates

    finally:
        workbook.close()


def print_candidate_summary(candidates):

    status_counts = {
        "PRESENT": 0,
        "INCOMPLETE": 0,
        "NO_MARKS": 0,
        "REVIEW_REQUIRED": 0
    }

    for candidate in candidates:
        status_counts[candidate["status"]] += 1

    print("\n========== CANDIDATE SUMMARY ==========")

    print(f"Total candidates: {len(candidates)}")

    for status, count in status_counts.items():
        print(f"{status}: {count}")

    print("\n========== CANDIDATE DETAILS ==========")

    for candidate in candidates:

        print(
            f"\nExcel Row: {candidate['excel_row']} | "
            f"Status: {candidate['status']}"
        )

        if candidate["missing_assessments"]:
            print("Missing assessments:")

            for item in candidate["missing_assessments"]:
                print(f"  - {item}")

        if candidate["validation_errors"]:
            print("Validation errors:")

            for error in candidate["validation_errors"]:
                print(f"  - {error}")

    print("\n=======================================")
