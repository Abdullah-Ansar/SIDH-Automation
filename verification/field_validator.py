
def normalize_assessment_type(value):
    return value.strip().lower()


def is_zero_maximum(details):
    """
    Check whether an assessment has maximum marks equal to zero.
    """

    if details is None:
        return False

    maximum_marks = details.get("max_marks")

    return maximum_marks is not None and float(maximum_marks) == 0


def validate_portal_structure(excel_structure, portal_structure):

    errors = []
    warnings = []

    excel_units = {
        nos["code"]: nos
        for nos in excel_structure["nos_units"]
    }

    portal_units = {
        nos["code"]: nos
        for nos in portal_structure["nos_units"]
    }

    # STEP 1: Compare NOS codes.

    for code in excel_units:

        if code not in portal_units:
            errors.append(
                f"NOS missing on portal: {code}"
            )

    for code in portal_units:

        if code not in excel_units:
            errors.append(
                f"Unexpected NOS on portal: {code}"
            )

    # STEP 2: Compare assessment fields.

    for code in excel_units:

        if code not in portal_units:
            continue

        excel_assessments = {
            normalize_assessment_type(name): details
            for name, details
            in excel_units[code]["assessments"].items()
        }

        portal_assessments = {
            normalize_assessment_type(name): details
            for name, details
            in portal_units[code]["assessments"].items()
        }

        all_assessment_types = (
            set(excel_assessments)
            | set(portal_assessments)
        )

        for assessment_type in all_assessment_types:

            excel_details = excel_assessments.get(
                assessment_type
            )

            portal_details = portal_assessments.get(
                assessment_type
            )

            # Assessment exists only in Excel.
            if portal_details is None:

                if is_zero_maximum(excel_details):
                    continue

                errors.append(
                    f"{code}: {assessment_type} missing on portal"
                )

                continue

            # Assessment exists only on portal.
            if excel_details is None:

                if is_zero_maximum(portal_details):
                    continue

                errors.append(
                    f"{code}: {assessment_type} missing in Excel"
                )

                continue

            excel_max = excel_details.get("max_marks")
            portal_max = portal_details.get("max_marks")

            # Maximum marks could not be detected.
            if excel_max is None or portal_max is None:

                errors.append(
                    f"{code}: {assessment_type} maximum marks "
                    "could not be verified"
                )

                continue

            excel_max = float(excel_max)
            portal_max = float(portal_max)

            # Both sides have zero maximum marks.
            if excel_max == 0 and portal_max == 0:
                continue

            # One side is zero and the other is nonzero,
            # or both have different maximum marks.
            if excel_max != portal_max:

                errors.append(
                    f"{code}: {assessment_type} maximum marks "
                    f"mismatch (Excel: {excel_max}, "
                    f"Portal: {portal_max})"
                )

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings
    }


def print_validation_report(result):

    print("\n========== STRUCTURE VALIDATION ==========")

    if result["is_valid"]:
        print("Structure validation passed.")
    else:
        print("Structure validation failed.")

    print("\nErrors:")

    for error in result["errors"]:
        print("-", error)

    if not result["errors"]:
        print("None")

    print("\nWarnings:")

    for warning in result["warnings"]:
        print("-", warning)

    if not result["warnings"]:
        print("None")

    print("==========================================")
