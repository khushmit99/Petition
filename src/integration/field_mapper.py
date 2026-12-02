"""
PETITION-automation — Extraction-to-Template Field Mapper
Connects PetitionRecord schema to MasterTemplateFiller dynamic field format.
Enforces strict role separation, missing-data handling, review flags,
and Kruti Dev Hindi encoding.
"""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from utils.kruti_dev import unicode_to_kruti_dev
from utils.transliteration import transliterate_hindi_name


def format_letter_date(date_str: Optional[str]) -> str:
    """Formats DD/MM/YYYY into DD-Mon-YYYY (e.g. 24/09/2026 -> 24-Sep-2026)."""
    if not date_str:
        return datetime.now().strftime("%d-%b-%Y")
    try:
        parts = date_str.split("/")
        if len(parts) == 3:
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
            dt = datetime(year, month, day)
            return dt.strftime("%d-%b-%Y")
    except Exception:
        pass
    return date_str


def map_record_to_template_data(record: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Explicitly maps a validated PetitionRecord to MasterTemplateFiller input data.

    Returns:
        (template_data, mapping_metadata)
        - template_data: dict of string values for run-level substitution.
        - mapping_metadata: audit trail of populated vs blank fields, confidences,
          and unresolved review fields.
    """
    parties = {p.get("role"): p for p in record.get("parties", []) if p.get("role")}
    case = record.get("case", {})
    vehicle = record.get("vehicle", {})
    accident = record.get("accident", {})

    claimant = parties.get("claimant")
    injured = parties.get("injured_person")
    owner = parties.get("vehicle_owner")
    driver = parties.get("driver")
    insurer = parties.get("insurance_company")

    template_data: Dict[str, Any] = {}
    populated_fields: List[str] = []
    blank_fields: List[str] = []
    unresolved_review_fields: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # 1. Recipient (Vehicle Owner / Insured per R2-03, never Claimant per R2-02)
    # -------------------------------------------------------------------------
    if owner and owner.get("name_english") and not owner.get("review_flag"):
        template_data["recipient_name"] = owner["name_english"].strip()
        template_data["recipient_role_label"] = "(Insured)"
        populated_fields.append("recipient_name")

        def _clean_address(addr: Optional[str]) -> str:
            if not addr:
                return ""
            addr_str = addr.strip()
            if re.search(r"[\u0900-\u097F]", addr_str):
                return transliterate_hindi_name(addr_str)
            return addr_str

        addr1 = _clean_address(owner.get("address_line1"))
        if addr1:
            template_data["recipient_address_line1"] = addr1
            populated_fields.append("recipient_address_line1")
        else:
            template_data["recipient_address_line1"] = ""
            blank_fields.append("recipient_address_line1")

        addr2 = _clean_address(owner.get("address_line2"))
        if addr2:
            template_data["recipient_address_line2"] = addr2
            populated_fields.append("recipient_address_line2")
        else:
            template_data["recipient_address_line2"] = ""
            blank_fields.append("recipient_address_line2")
    else:
        # Owner missing or flagged for review (e.g. petition 5_1 placeholder dots)
        template_data["recipient_name"] = ""
        template_data["recipient_role_label"] = ""
        template_data["recipient_address_line1"] = ""
        template_data["recipient_address_line2"] = ""
        blank_fields.extend(["recipient_name", "recipient_address_line1", "recipient_address_line2"])
        if owner and owner.get("review_flag"):
            unresolved_review_fields.append({
                "field": "vehicle_owner",
                "reason": owner.get("notes") or "Vehicle owner left blank (dots) in petition.",
                "action": "Left recipient block blank in letter per R3-02."
            })

    # -------------------------------------------------------------------------
    # 2. Letter Date (Paragraph 3) — always today's current date
    # -------------------------------------------------------------------------
    template_data["letter_date"] = datetime.now().strftime("%d-%b-%Y")
    populated_fields.append("letter_date")

    # -------------------------------------------------------------------------
    # 3. Case Number (Paragraph 7 & 15, blank on filing -> blank per R3-02)
    # -------------------------------------------------------------------------
    if case.get("case_number"):
        template_data["case_number"] = str(case["case_number"]).strip()
        populated_fields.append("case_number")
    else:
        template_data["case_number"] = ""
        blank_fields.append("case_number")

    # -------------------------------------------------------------------------
    # 4. Vehicle Registration Number (Paragraph 8 & 13)
    # -------------------------------------------------------------------------
    if vehicle.get("review_flag"):
        # Ambiguous raw OCR candidates across pages (e.g. 23362)
        # Mandatory Requirement 4 & 5: Do NOT silently select a candidate. Leave blank.
        template_data["vehicle_registration_number"] = ""
        blank_fields.append("vehicle_registration_number")
        unresolved_review_fields.append({
            "field": "vehicle.registration_number",
            "candidates": vehicle.get("raw_candidates", []),
            "reason": vehicle.get("notes") or "Conflicting raw OCR readings across pages.",
            "action": "Left vehicle registration blank in letter per R3-02 and Phase 4 requirements."
        })
    elif vehicle.get("registration_number"):
        template_data["vehicle_registration_number"] = vehicle["registration_number"].strip()
        populated_fields.append("vehicle_registration_number")
    else:
        template_data["vehicle_registration_number"] = ""
        blank_fields.append("vehicle_registration_number")

    # -------------------------------------------------------------------------
    # 5. Accident Date (Paragraph 9 & 13)
    # -------------------------------------------------------------------------
    if accident.get("date"):
        template_data["accident_date"] = str(accident["date"]).strip()
        populated_fields.append("accident_date")
    else:
        template_data["accident_date"] = ""
        blank_fields.append("accident_date")

    # -------------------------------------------------------------------------
    # 6. Insurance Claim Number (Paragraph 10, labeled CLAIM NO. -)
    # -------------------------------------------------------------------------
    # Strictly separate insurance claim number from policy number, FIR number,
    # MACT case number, and compensation amount. Never copy policy number into claim number.
    claim_val = case.get("claim_number") or (insurer.get("claim_number") if insurer else None)
    if claim_val:
        template_data["claim_number"] = str(claim_val).strip()
        populated_fields.append("claim_number")
    else:
        template_data["claim_number"] = ""
        blank_fields.append("claim_number")
        if insurer and insurer.get("policy_number"):
            unresolved_review_fields.append({
                "field": "claim_number",
                "policy_number_present": insurer.get("policy_number"),
                "reason": "Insurance policy number exists in petition, but distinct claim number is absent.",
                "action": "Left CLAIM NO. blank in letter per strict field separation rules."
            })
        else:
            unresolved_review_fields.append({
                "field": "claim_number",
                "reason": "Insurance claim number absent in petition.",
                "action": "Left CLAIM NO. blank in letter per R3-02."
            })

    # -------------------------------------------------------------------------
    # 7. Court Location (Paragraph 11)
    # -------------------------------------------------------------------------
    if case.get("court_location"):
        template_data["court_location"] = str(case["court_location"]).strip()
        populated_fields.append("court_location")
    else:
        template_data["court_location"] = ""
        blank_fields.append("court_location")

    # -------------------------------------------------------------------------
    # 8. Insurer Name in Kruti Dev (Paragraph 13 Body)
    # -------------------------------------------------------------------------
    if insurer and insurer.get("name_kruti_dev"):
        template_data["insurance_company_name_kruti"] = insurer["name_kruti_dev"].strip()
        populated_fields.append("insurance_company_name_kruti")
    else:
        template_data["insurance_company_name_kruti"] = ""
        blank_fields.append("insurance_company_name_kruti")

    # -------------------------------------------------------------------------
    # 9. Injured Person Name in Kruti Dev (Paragraph 13 & 14)
    # -------------------------------------------------------------------------
    if injured and injured.get("name_hindi"):
        kruti_injured = unicode_to_kruti_dev(injured["name_hindi"])
        template_data["injured_person_name_kruti"] = kruti_injured
        populated_fields.append("injured_person_name_kruti")
    else:
        template_data["injured_person_name_kruti"] = ""
        blank_fields.append("injured_person_name_kruti")

    # -------------------------------------------------------------------------
    # 10. CC Line (Paragraph 32)
    # -------------------------------------------------------------------------
    if insurer and insurer.get("review_flag"):
        # Branch is ambiguous or disputed (e.g. 23362 Indore vs Bhopal)
        # Mandatory Requirement 5 & 6: Never invent branch or choose without evidence.
        template_data["insurance_company_cc_line"] = ""
        blank_fields.append("insurance_company_cc_line")
        unresolved_review_fields.append({
            "field": "insurance_company.cc_line",
            "branch": insurer.get("branch"),
            "reason": insurer.get("notes") or "Branch discrepancy between memo of parties and policy clause.",
            "action": "Left CC line blank in letter to prevent inventing branch details."
        })
    elif insurer and insurer.get("cc_line"):
        template_data["insurance_company_cc_line"] = insurer["cc_line"].strip()
        populated_fields.append("insurance_company_cc_line")
    else:
        template_data["insurance_company_cc_line"] = ""
        blank_fields.append("insurance_company_cc_line")

    mapping_metadata = {
        "source_file": record.get("source_file"),
        "populated_fields": populated_fields,
        "blank_fields": blank_fields,
        "unresolved_review_fields": unresolved_review_fields,
        "overall_confidence": record.get("extraction_report", {}).get("overall_confidence", 0.0),
        "requires_human_review": len(unresolved_review_fields) > 0 or record.get("extraction_report", {}).get("requires_human_review", False)
    }

    return template_data, mapping_metadata
