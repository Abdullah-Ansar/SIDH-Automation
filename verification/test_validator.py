
from verification.field_validator import (
    validate_portal_structure,
    print_validation_report
)


# Excel contains two NOS units.
excel_structure = {
    "nos_units": [
        {
            "code": "CON/N0101",
            "assessments": {
                "theory": {"max_marks": 30},
                "practical": {"max_marks": 60}
            }
        },
        {
            "code": "CON/N0105",
            "assessments": {
                "theory": {"max_marks": 30},
                "practical": {"max_marks": 60}
            }
        }
    ]
}


# Portal is missing CON/N0105
# and contains an unexpected CON/N0106.
portal_structure = {
    "nos_units": [
        {
            "code": "CON/N0101",
            "assessments": {
                "theory": {"max_marks": 30},
                "practical": {"max_marks": 60}
            }
        },
        {
            "code": "CON/N0106",
            "assessments": {
                "theory": {"max_marks": 30},
                "practical": {"max_marks": 60}
            }
        }
    ]
}


result = validate_portal_structure(
    excel_structure,
    portal_structure
)

print_validation_report(result)
