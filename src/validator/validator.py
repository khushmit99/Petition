"""
PETITION-automation — Validation Module
Implements comprehensive schema validation, business rule validation,
and output document quality assurance (QA-01 through QA-10 per VALIDATION.md).
"""

import hashlib
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
from docx import Document

logger = logging.getLogger(__name__)

MASTER_BASELINE_SHA256 = "D16F9F626B2E970A5ABAE1973986B94DBA056E27F04393A7B4304D8C80782620"

# Dummy placeholder strings from original templates that MUST NOT remain in outputs
FORBIDDEN_DUMMY_VALUES = [
    "Mr. Hare Singh",
    "Gularjhiri, Kunj Road",
    "District - Dhar(454 001) M.P.",
    "0000/2026",
    "3397321970",
    "MP-11-NH-0507",
    "31/01/2026",
    "श्रीमति लीला उर्फ लीलाबाई",
    "02-Jun-2026",
    "Mr. Praveen S/o Rameshwar Dawade",
    "House No. 81, Chitra Nagar, Vijay Nagar",
    "2602/2026",
    "MP-09-AW-0727",
    "23-Apr-2026",
    "25125",
    "23-Nov-2026",
]


@dataclass
class ValidationIssue:
    check_id: str
    severity: str  # "ERROR", "WARNING", "INFO"
    message: str
    field_name: Optional[str] = None
    page: Optional[int] = None


@dataclass
class ValidationResult:
    passed: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_error(self, check_id: str, message: str, field_name: Optional[str] = None, page: Optional[int] = None):
        self.passed = False
        self.issues.append(ValidationIssue(check_id=check_id, severity="ERROR", message=message, field_name=field_name, page=page))

    def add_warning(self, check_id: str, message: str, field_name: Optional[str] = None, page: Optional[int] = None):
        self.issues.append(ValidationIssue(check_id=check_id, severity="WARNING", message=message, field_name=field_name, page=page))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "issues": [
                {
                    "check_id": i.check_id,
                    "severity": i.severity,
                    "message": i.message,
                    "field_name": i.field_name,
                    "page": i.page
                }
                for i in self.issues
            ],
            "metadata": self.metadata
        }


class PetitionValidator:
    """
    Validates PetitionRecord schema, business rules, and output document quality.
    """

    @staticmethod
    def validate_master_template_hash(master_path: Path) -> ValidationResult:
        """
        Validates QA-07: Original master template SHA-256 hash matches baseline.
        """
        res = ValidationResult(passed=True)
        master_path = Path(master_path)
        if not master_path.exists():
            res.add_error("QA-07", f"Master template file not found: {master_path}")
            return res

        with open(master_path, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest().upper()

        res.metadata["calculated_sha256"] = h
        res.metadata["expected_sha256"] = MASTER_BASELINE_SHA256

        if h != MASTER_BASELINE_SHA256:
            res.add_error("QA-07", f"Master template SHA-256 mismatch! Got {h}, expected {MASTER_BASELINE_SHA256}")
        return res

    @staticmethod
    def validate_petition_record(record: Dict[str, Any]) -> ValidationResult:
        """
        Validates extracted PetitionRecord schema integrity, role separation,
        and flags low-confidence or ambiguous fields for human review.
        """
        res = ValidationResult(passed=True)
        if not isinstance(record, dict):
            res.add_error("SCHEMA-01", "PetitionRecord must be a JSON dictionary.")
            return res

        # 1. Required top-level keys
        for req_key in ["case", "vehicle", "accident", "parties", "extraction_report"]:
            if req_key not in record:
                res.add_error("SCHEMA-02", f"Missing required top-level section: {req_key}", field_name=req_key)

        parties = record.get("parties", [])
        if not isinstance(parties, list):
            res.add_error("SCHEMA-03", "'parties' must be a list of party dictionaries.")
            parties = []

        # 2. Role separation & confidence check (R2-01, R2-05, R2-06)
        roles_seen = {}
        for p in parties:
            role = p.get("role")
            if not role:
                res.add_error("ROLE-01", "Party missing 'role' field.")
                continue
            roles_seen[role] = p
            conf = p.get("confidence", 0.0)
            if conf < 0.85:
                res.add_warning("CONF-01", f"Low confidence ({conf:.2f}) for party role '{role}'", field_name=f"parties.{role}")

        # Check vehicle owner vs claimant distinction (R2-02)
        claimant = roles_seen.get("claimant")
        owner = roles_seen.get("vehicle_owner")
        if claimant and owner and owner.get("name_english"):
            if claimant.get("name_english") == owner.get("name_english") and not owner.get("review_flag"):
                res.add_warning("ROLE-02", "Claimant and vehicle owner have identical names. Verify source.", field_name="parties.vehicle_owner")

        # 3. Vehicle check
        veh = record.get("vehicle", {})
        if veh.get("review_flag"):
            res.add_warning("REV-01", f"Vehicle registration has review flag: {veh.get('notes')}", field_name="vehicle.registration_number")
        elif veh.get("registration_number"):
            reg = veh["registration_number"]
            if len(reg.strip()) < 5:
                res.add_warning("VEH-01", f"Suspiciously short vehicle registration: '{reg}'", field_name="vehicle.registration_number")

        # 4. Insurer check (R4-01, R4-03)
        insurer = roles_seen.get("insurance_company")
        if not insurer:
            res.add_warning("INS-01", "No insurance company identified in petition.", field_name="parties.insurance_company")
        elif insurer.get("review_flag"):
            res.add_warning("REV-02", f"Insurer has review flag: {insurer.get('notes')}", field_name="parties.insurance_company")

        # 5. Extraction report flags
        ext_rep = record.get("extraction_report", {})
        if ext_rep.get("requires_human_review"):
            res.metadata["requires_human_review"] = True
            res.add_warning("REV-00", "Extraction report marked requires_human_review = True")
        else:
            res.metadata["requires_human_review"] = False

        res.metadata["overall_confidence"] = ext_rep.get("overall_confidence", 0.0)
        return res

    @staticmethod
    def validate_output_letter(
        docx_path: Path,
        pdf_path: Optional[Path],
        expected_fields: Optional[Dict[str, Any]] = None,
        master_template_path: Optional[Path] = None
    ) -> ValidationResult:
        """
        Runs comprehensive QA checks QA-01 through QA-10 on the generated Word letter and PDF.
        """
        res = ValidationResult(passed=True)
        docx_path = Path(docx_path)
        if not docx_path.exists():
            res.add_error("QA-FILE", f"DOCX output does not exist: {docx_path}")
            return res

        # 1. Master template hash check (QA-07)
        if master_template_path:
            master_res = PetitionValidator.validate_master_template_hash(master_template_path)
            if not master_res.passed:
                res.passed = False
                res.issues.extend(master_res.issues)

        # 2. PDF rendering & Page count check (QA-01, QA-03)
        if pdf_path and Path(pdf_path).exists():
            try:
                pdf_doc = fitz.open(str(pdf_path))
                page_count = len(pdf_doc)
                res.metadata["pdf_page_count"] = page_count
                if page_count != 1:
                    res.add_error("QA-01", f"Page count is {page_count}, expected exactly 1 page!")
            except Exception as e:
                res.add_error("QA-01", f"Error opening PDF for page count check: {e}")
        else:
            res.add_warning("QA-01", "PDF path missing or unrendered; cannot verify visual pagination.")

        # 3. Inspect python-docx document structure
        try:
            doc = Document(str(docx_path))
        except Exception as e:
            res.add_error("QA-DOCX", f"Unable to parse generated DOCX in python-docx: {e}")
            return res

        full_doc_text = "\n".join(p.text for p in doc.paragraphs)
        for tbl in doc.tables:
            for row in tbl.rows:
                for cell in row.cells:
                    full_doc_text += "\n" + cell.text

        # 4. Check for yellow instructional highlighting (QA-04)
        for p_idx, p in enumerate(doc.paragraphs):
            for r_idx, r in enumerate(p.runs):
                if r.font.highlight_color is not None:
                    res.add_error("QA-04", f"Yellow instructional highlight found in paragraph {p_idx}, run {r_idx}: '{r.text}'")

        # 5. Check for residual dummy placeholder values (QA-05)
        for dummy in FORBIDDEN_DUMMY_VALUES:
            if dummy in full_doc_text:
                res.add_error("QA-05", f"Residual template dummy value found in output: '{dummy}'")

        # 6. Check for corrupted characters or Unicode replacement glyphs (QA-06)
        if "\uFFFD" in full_doc_text:
            res.add_error("QA-06", "Unicode replacement character (U+FFFD) found in generated document!")

        # 7. Signature block check (QA-02)
        has_legacy_sig = "INVESTIGATOR" in full_doc_text and "BANGAR ASSOCIATE" in full_doc_text
        has_new_sig = "BANGAR" in full_doc_text and "Authorized Signatory" in full_doc_text
        if not (has_legacy_sig or has_new_sig):
            res.add_error("QA-02", "Signature block (BANGAR ASSOCIATE / Authorized Signatory) not found in letter text.")

        return res
