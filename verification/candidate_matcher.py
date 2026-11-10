
import re


CANDIDATE_ID_PATTERN = re.compile(
    r"Candidate\s*ID\s*[-:]\s*(CAN_[A-Z0-9]+)",
    re.IGNORECASE
)


def normalize_candidate_id(value):

    if value is None:
        return ""

    return str(value).strip().upper()


def extract_portal_candidate_id(page):

    heading = page.locator(
        "h2.txt-normal.font-22.pb-3.border-bottom"
    )

    if heading.count() != 1:
        raise RuntimeError(
            "Could not identify exactly one candidate heading."
        )

    heading_text = heading.first.inner_text()

    match = CANDIDATE_ID_PATTERN.search(heading_text)

    if not match:
        raise RuntimeError(
            "Could not extract SIDH Candidate ID."
        )

    return normalize_candidate_id(match.group(1))


def match_candidate(page, candidates):

    portal_candidate_id = extract_portal_candidate_id(page)

    matches = []

    for candidate in candidates:

        excel_candidate_id = normalize_candidate_id(
            candidate.get("candidate_id")
        )

        if excel_candidate_id == portal_candidate_id:
            matches.append(candidate)

    if len(matches) == 0:
        return {
            "status": "NOT_FOUND",
            "candidate": None,
            "message": "No matching Excel candidate found."
        }

    if len(matches) > 1:
        return {
            "status": "DUPLICATE",
            "candidate": None,
            "message": "Multiple Excel records matched."
        }

    matched_candidate = matches[0]

    candidate_status = matched_candidate.get("status")

    if candidate_status == "NO_MARKS":
        return {
            "status": "SKIP",
            "candidate": matched_candidate,
            "message": "Candidate has no marks. Skip this candidate."
        }

    if candidate_status in ("INCOMPLETE", "REVIEW_REQUIRED"):
        return {
            "status": "REVIEW_REQUIRED",
            "candidate": matched_candidate,
            "message": "Candidate requires manual review."
        }

    if candidate_status != "PRESENT":
        return {
            "status": "INVALID_STATUS",
            "candidate": None,
            "message": "Unrecognized candidate status."
        }

    return {
        "status": "MATCHED",
        "candidate": matched_candidate,
        "message": "Candidate matched successfully."
    }


def print_match_result(result):

    print("\n========== CANDIDATE MATCH RESULT ==========")
    print("Status:", result["status"])
    print("Message:", result["message"])

    candidate = result.get("candidate")

    if candidate is not None:
        print("Excel row:", candidate.get("excel_row"))

    print("============================================")
