"""
PETITION-automation — Review and Approval Manager
Identifies unresolved fields, presents source evidence and page citations,
and records explicit user decisions in the audit log before letter generation.
"""

from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple


@dataclass
class ReviewItem:
    field: str
    current_value: Any
    reason: str
    evidence: str
    source_page: Optional[int]
    recommended_action: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ReviewManager:
    """
    Identifies unresolved review items and manages approval decisions.
    """

    @staticmethod
    def identify_unresolved_fields(record: Dict[str, Any]) -> List[ReviewItem]:
        items: List[ReviewItem] = []

        parties = {p.get("role"): p for p in record.get("parties", []) if p.get("role")}
        case = record.get("case", {})
        vehicle = record.get("vehicle", {})
        accident = record.get("accident", {})

        # 1. Missing vehicle owner / recipient
        owner = parties.get("vehicle_owner")
        if not owner or not owner.get("name_english") or owner.get("review_flag"):
            items.append(ReviewItem(
                field="recipient (vehicle_owner)",
                current_value=owner.get("name_english") if owner else None,
                reason=owner.get("notes") if owner else "Vehicle owner missing or unrecorded in petition.",
                evidence=str(owner.get("source_evidence") if owner else "No owner mention"),
                source_page=owner.get("source_page") if owner else None,
                recommended_action="LEAVE_BLANK (Letter recipient block will be left blank per R3-02)"
            ))

        # 2. Ambiguous vehicle registration
        if vehicle.get("review_flag"):
            candidates = vehicle.get("raw_candidates", [])
            items.append(ReviewItem(
                field="vehicle.registration_number",
                current_value=candidates or vehicle.get("registration_number"),
                reason=vehicle.get("notes") or "Ambiguous or conflicting registration readings across pages.",
                evidence=str(vehicle.get("source_evidence", "")),
                source_page=vehicle.get("source_page"),
                recommended_action="LEAVE_BLANK (Field will remain blank in letter; no silent choice)"
            ))

        # 3. Unresolved insurer branch or CC line
        insurer = parties.get("insurance_company")
        if not insurer:
            items.append(ReviewItem(
                field="insurance_company",
                current_value=None,
                reason="Insurance company could not be identified.",
                evidence="No insurer found in petition text",
                source_page=None,
                recommended_action="LEAVE_BLANK"
            ))
        elif insurer.get("review_flag"):
            items.append(ReviewItem(
                field="insurance_company.cc_line",
                current_value=insurer.get("cc_line"),
                reason=insurer.get("notes") or "Branch ambiguity/discrepancy across petition pages.",
                evidence=str(insurer.get("source_evidence", "")),
                source_page=insurer.get("source_page"),
                recommended_action="LEAVE_BLANK (Suppress CC line to prevent inventing branch details per R4-03)"
            ))

        # 4. Missing or unassigned MACT case number
        if not case.get("case_number"):
            items.append(ReviewItem(
                field="case.case_number",
                current_value=None,
                reason="MACT case number blank or unassigned on petition filing.",
                evidence=str(case.get("source_evidence", "")),
                source_page=case.get("source_page"),
                recommended_action="LEAVE_BLANK (Field will remain blank per R3-02)"
            ))

        # 4b. Missing insurance claim number
        claim_num = case.get("claim_number") or (insurer.get("claim_number") if insurer else None)
        if not claim_num:
            items.append(ReviewItem(
                field="case.claim_number",
                current_value=None,
                reason="Insurance claim number absent or unassigned in petition.",
                evidence=f"Policy number present: {insurer.get('policy_number')}" if insurer and insurer.get('policy_number') else "No claim/policy number in petition",
                source_page=insurer.get("source_page") if insurer else None,
                recommended_action="LEAVE_BLANK (Field will remain blank per R3-02; do not substitute policy number)"
            ))

        # 5. Low-confidence dates or parties
        for role, p in parties.items():
            if p.get("confidence", 1.0) < 0.85:
                items.append(ReviewItem(
                    field=f"parties.{role}.confidence",
                    current_value=p.get("confidence"),
                    reason=f"Confidence ({p.get('confidence'):.2f}) is below standard threshold (0.85).",
                    evidence=str(p.get("source_evidence", "")),
                    source_page=p.get("source_page"),
                    recommended_action="APPROVE_AS_IS or LEAVE_BLANK"
                ))

        return items

    @staticmethod
    def format_review_prompt(items: List[ReviewItem], filename: str) -> str:
        """Formats human-readable summary of unresolved items for console or logs."""
        lines = [f"\n=== HUMAN REVIEW REQUIRED: {filename} ==="]
        for idx, it in enumerate(items, 1):
            lines.append(f"\n[{idx}] Field: {it.field}")
            lines.append(f"    Current Value: {it.current_value}")
            lines.append(f"    Reason: {it.reason}")
            lines.append(f"    Evidence: \"{it.evidence}\" (Page {it.source_page or 'N/A'})")
            lines.append(f"    Recommendation: {it.recommended_action}")
        lines.append("\n============================================")
        return "\n".join(lines)
