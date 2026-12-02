"""
PETITION-automation — Master Template Filler
Phase 2 Prototype Module

Safely populates dynamic fields in a working copy of the master Word letter
using run-level substitution while strictly preserving formatting, fonts,
layout, and legacy Kruti Dev Hindi encoding.
"""

import json
import logging
import os
import re
import shutil
from pathlib import Path
from typing import Any, Dict, Optional

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

logger = logging.getLogger(__name__)


def remove_highlight(run) -> None:
    """Removes highlight formatting from a run if present."""
    rPr = run._r.find(qn("w:rPr"))
    if rPr is not None:
        hl = rPr.find(qn("w:highlight"))
        if hl is not None:
            rPr.remove(hl)


class MasterTemplateFiller:
    """
    Fills the master letter template working copy with validated case data.
    Operates strictly at run level. Never clears or overwrites full paragraphs.
    """

    def __init__(self, master_docx_path: Path):
        self.master_docx_path = Path(master_docx_path)
        if not self.master_docx_path.exists():
            raise FileNotFoundError(f"Master docx template not found: {self.master_docx_path}")

    def fill_letter(self, data: Dict[str, Any], output_path: Path) -> Path:
        """
        Populate dynamic fields in the master template copy and save to output_path.

        Args:
            data: Dictionary of field values (strings).
            output_path: Destination path for the filled .docx document.

        Returns:
            Path to the filled .docx document.
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Always work on a fresh copy
        shutil.copy2(self.master_docx_path, output_path)
        doc = Document(str(output_path))
        paras = doc.paragraphs

        if len(paras) < 33:
            raise ValueError(
                f"Master template structure error: expected at least 33 paragraphs, got {len(paras)}"
            )

        # Auto-detect BANGAR'S ASSOCIATE format (from 134 C Letter - Insured Visit - Death Case.doc)
        if len(paras) >= 35 and paras[2].text.strip().startswith("Date :"):
            return self._fill_bangars_format(doc, paras, data, output_path)

        # -------------------------------------------------------------
        # 1. Recipient Name & Letter Date (Paragraph 3)
        # -------------------------------------------------------------
        p3 = paras[3]
        name_len = 0
        if "recipient_name" in data:
            name_text = str(data["recipient_name"] or "").strip()
            if name_text and data.get("recipient_role_label"):
                name_text = f"{name_text} {data['recipient_role_label'].strip()}"
            name_len = len(name_text)
            if len(p3.runs) > 0:
                p3.runs[0].text = name_text
                remove_highlight(p3.runs[0])

        if "letter_date" in data:
            # Dynamically balance spacing between recipient name and right-aligned date
            # Baseline: name was 27 chars, spaces were 97.
            if len(p3.runs) >= 6:
                name_diff = name_len - 27 if name_len > 0 else -10
                needed_spaces = max(8, min(97, 97 - int(name_diff * 1.8)))
                p3.runs[1].text = " " * needed_spaces
                for r_idx in range(2, 6):
                    p3.runs[r_idx].text = ""

            if len(p3.runs) >= 10:
                p3.runs[6].text = str(data["letter_date"] or "").strip()
                remove_highlight(p3.runs[6])
                p3.runs[7].text = ""
                p3.runs[8].text = ""
                p3.runs[9].text = ""

        # -------------------------------------------------------------
        # 2. Recipient Address Line 1 (Paragraph 4)
        # -------------------------------------------------------------
        p4 = paras[4]
        if "recipient_address_line1" in data:
            if len(p4.runs) > 0:
                p4.runs[0].text = str(data["recipient_address_line1"] or "").strip()
                remove_highlight(p4.runs[0])

        # -------------------------------------------------------------
        # 3. Recipient Address Line 2 (Paragraph 5)
        # -------------------------------------------------------------
        p5 = paras[5]
        if "recipient_address_line2" in data:
            # Runs 0..6: collapse into Run 0
            if len(p5.runs) >= 7:
                p5.runs[0].text = str(data["recipient_address_line2"] or "").strip()
                remove_highlight(p5.runs[0])
                for r_idx in range(1, 7):
                    p5.runs[r_idx].text = ""

        # -------------------------------------------------------------
        # 4. Subject Line Case Number (Paragraph 7)
        # -------------------------------------------------------------
        p7 = paras[7]
        if "case_number" in data:
            # Run 6: "0000/2026"
            if len(p7.runs) > 6:
                p7.runs[6].text = str(data["case_number"] or "").strip()
                remove_highlight(p7.runs[6])

        # -------------------------------------------------------------
        # 5. Header Vehicle Registration Number (Paragraph 8)
        # -------------------------------------------------------------
        p8 = paras[8]
        if "vehicle_registration_number" in data:
            # Run 6: "MP-11-NH-0507"
            if len(p8.runs) > 6:
                p8.runs[6].text = str(data["vehicle_registration_number"] or "").strip()
                remove_highlight(p8.runs[6])

        # -------------------------------------------------------------
        # 6. Header Accident Date (Paragraph 9)
        # -------------------------------------------------------------
        p9 = paras[9]
        if "accident_date" in data:
            # Run 4: "31/01/2026"
            if len(p9.runs) > 4:
                p9.runs[4].text = str(data["accident_date"] or "").strip()
                remove_highlight(p9.runs[4])

        # -------------------------------------------------------------
        # 7. Header Claim Number (Paragraph 10)
        # -------------------------------------------------------------
        p10 = paras[10]
        if "claim_number" in data:
            # Run 4: "3397321970"
            if len(p10.runs) > 4:
                p10.runs[4].text = str(data["claim_number"] or "").strip()
                remove_highlight(p10.runs[4])

        # -------------------------------------------------------------
        # 8. Header Court Location (Paragraph 11)
        # -------------------------------------------------------------
        p11 = paras[11]
        if "court_location" in data:
            # Runs 7..9: [7]="Indore", [8]="(", [9]="MADHYA PRADESH)"
            if len(p11.runs) >= 10:
                p11.runs[7].text = str(data["court_location"] or "").strip()
                remove_highlight(p11.runs[7])
                p11.runs[8].text = ""
                p11.runs[9].text = ""

        # -------------------------------------------------------------
        # 9. Hindi Body Paragraph 1 (Paragraph 13)
        # -------------------------------------------------------------
        p13 = paras[13]
        # 9a. Insurer Name in Kruti Dev (Runs 1..4)
        if "insurance_company_name_kruti" in data:
            ins_kruti = str(data["insurance_company_name_kruti"] or "").strip()
            if len(p13.runs) > 4:
                p13.runs[1].text = ins_kruti
                remove_highlight(p13.runs[1])
                p13.runs[2].text = ""
                p13.runs[3].text = ""
                p13.runs[4].text = " dh vksj ls" if ins_kruti else ""  # Preserve "की ओर से" suffix if present
                remove_highlight(p13.runs[4])

        # 9b. Vehicle Reg No in Body (Run 11)
        if "vehicle_registration_number" in data:
            if len(p13.runs) > 11:
                p13.runs[11].text = str(data["vehicle_registration_number"] or "").strip()
                remove_highlight(p13.runs[11])

        # 9c. Accident Date in Body (Run 15)
        if "accident_date" in data:
            if len(p13.runs) > 15:
                p13.runs[15].text = str(data["accident_date"] or "").strip()
                remove_highlight(p13.runs[15])

        # 9d. Injured Person Name in Kruti Dev (Run 21)
        if "injured_person_name_kruti" in data:
            if len(p13.runs) > 21:
                # Remove hardcoded template dummy title ' Jhefr' (श्रीमति) from Run 19
                if len(p13.runs) > 19:
                    p13.runs[19].text = ""
                    remove_highlight(p13.runs[19])
                p13.runs[21].text = str(data["injured_person_name_kruti"] or "").strip()
                remove_highlight(p13.runs[21])

        # -------------------------------------------------------------
        # 10. Hindi Body Paragraph 2 (Paragraph 14)
        # -------------------------------------------------------------
        p14 = paras[14]
        # Injured Person Name in Kruti Dev (Run 0)
        if "injured_person_name_kruti" in data:
            if len(p14.runs) > 0:
                p14.runs[0].text = str(data["injured_person_name_kruti"] or "").strip()
                remove_highlight(p14.runs[0])

        # -------------------------------------------------------------
        # 11. Hindi Body Paragraph 3 (Paragraph 15)
        # -------------------------------------------------------------
        p15 = paras[15]
        # Case Number (Run 1)
        if "case_number" in data:
            if len(p15.runs) > 1:
                p15.runs[1].text = str(data["case_number"] or "").strip()
                remove_highlight(p15.runs[1])

        # -------------------------------------------------------------
        # 12. CC Line at Bottom (Paragraph 32)
        # -------------------------------------------------------------
        p32 = paras[32]
        if "insurance_company_cc_line" in data:
            cc_text = str(data["insurance_company_cc_line"] or "").strip()
            # Strip redundant "CC: 1." or "CC:" if present since Run 0 and Run 1 provide "CC: " and "1. "
            if cc_text:
                cc_text = re.sub(r"^CC:\s*(?:1\.\s*)?", "", cc_text, flags=re.IGNORECASE).strip()
            if len(p32.runs) >= 15:
                if cc_text:
                    p32.runs[0].text = "CC: "
                    p32.runs[1].text = "1. "
                    p32.runs[2].text = cc_text
                else:
                    # If blank/unresolved, clear the entire CC line including label to avoid orphaned "CC: 1."
                    p32.runs[0].text = ""
                    p32.runs[1].text = ""
                    p32.runs[2].text = ""
                remove_highlight(p32.runs[2])
                for r_idx in range(3, 15):
                    p32.runs[r_idx].text = ""

        # Remove trailing empty paragraphs to prevent blank second page spillover
        while len(doc.paragraphs) > 0 and doc.paragraphs[-1].text.strip() == "":
            p = doc.paragraphs[-1]
            p._element.getparent().remove(p._element)

        doc.save(str(output_path))
        return output_path

    def _fill_bangars_format(
        self, doc: Document, paras: list, data: Dict[str, Any], output_path: Path
    ) -> Path:
        """
        Fills the upgraded BANGAR'S ASSOCIATE master template format
        with dynamic Injury vs. Death body wording and strict 1-page control.
        """
        # 1. Right-aligned Date (P02)
        p2 = paras[2]
        if "letter_date" in data and len(p2.runs) > 0:
            dt_val = str(data["letter_date"] or "").strip()
            p2.runs[0].text = f"Date : {dt_val}" if dt_val else ""
            remove_highlight(p2.runs[0])
            for r in p2.runs[1:]:
                r.text = ""

        # 2. Recipient Name & Role Label (P04)
        p4 = paras[4]
        if "recipient_name" in data and len(p4.runs) >= 2:
            name_text = str(data["recipient_name"] or "").strip()
            role_label = str(data.get("recipient_role_label") or "").strip()
            p4.runs[0].text = name_text
            remove_highlight(p4.runs[0])
            p4.runs[1].text = f" {role_label}" if (name_text and role_label) else ""
            remove_highlight(p4.runs[1])
            for r in p4.runs[2:]:
                r.text = ""

        # 3. Recipient Address Line 1 (P05) & Line 2 (P06)
        p5 = paras[5]
        if "recipient_address_line1" in data and len(p5.runs) > 0:
            p5.runs[0].text = str(data["recipient_address_line1"] or "").strip()
            remove_highlight(p5.runs[0])
            for r in p5.runs[1:]:
                r.text = ""

        p6 = paras[6]
        if "recipient_address_line2" in data and len(p6.runs) > 0:
            p6.runs[0].text = str(data["recipient_address_line2"] or "").strip()
            remove_highlight(p6.runs[0])
            for r in p6.runs[1:]:
                r.text = ""

        # 4. Subject Line Case Number (P08: replace +++++ with u. and fill Case No)
        p8 = paras[8]
        if len(p8.runs) > 3:
            p8.runs[3].text = "u-"
            remove_highlight(p8.runs[3])
        if "case_number" in data and len(p8.runs) > 8:
            p8.runs[8].text = str(data["case_number"] or "").strip()
            remove_highlight(p8.runs[8])

        # 5. Header Vehicle Reg No (P09)
        p9 = paras[9]
        if "vehicle_registration_number" in data and len(p9.runs) > 6:
            p9.runs[6].text = str(data["vehicle_registration_number"] or "").strip()
            remove_highlight(p9.runs[6])
            for r in p9.runs[7:]:
                r.text = ""

        # 6. Header Accident Date (P10)
        p10 = paras[10]
        if "accident_date" in data and len(p10.runs) > 4:
            p10.runs[4].text = str(data["accident_date"] or "").strip()
            remove_highlight(p10.runs[4])

        # 7. Header Claim No (P11)
        p11 = paras[11]
        if "claim_number" in data and len(p11.runs) > 6:
            p11.runs[6].text = str(data["claim_number"] or "").strip()
            remove_highlight(p11.runs[6])

        # 8. Header Court Location (P12)
        p12 = paras[12]
        if "court_location" in data and len(p12.runs) >= 12:
            p12.runs[8].text = str(data["court_location"] or "").strip()
            remove_highlight(p12.runs[8])
            for r in p12.runs[9:]:
                r.text = ""

        # 9. Body Paragraph 1 (P14)
        p14 = paras[14]
        if "insurance_company_name_kruti" in data and len(p14.runs) > 9:
            ins_kruti = str(data["insurance_company_name_kruti"] or "").strip()
            p14.runs[1].text = "gesa"
            p14.runs[2].text = f" {ins_kruti}" if ins_kruti else ""
            remove_highlight(p14.runs[2])
            for idx in range(3, 9):
                p14.runs[idx].text = ""
            p14.runs[9].text = " dh vksj ls" if ins_kruti else ""
            remove_highlight(p14.runs[9])
            if len(p14.runs) > 11 and p14.runs[11].text == "”":
                p14.runs[11].text = "'"

        if "vehicle_registration_number" in data and len(p14.runs) > 16:
            p14.runs[16].text = str(data["vehicle_registration_number"] or "").strip()
            remove_highlight(p14.runs[16])

        if "accident_date" in data and len(p14.runs) > 21:
            p14.runs[21].text = str(data["accident_date"] or "").strip()
            remove_highlight(p14.runs[21])

        if "injured_person_name_kruti" in data and len(p14.runs) > 25:
            inj_kruti = str(data["injured_person_name_kruti"] or "").strip()
            p14.runs[25].text = f" {inj_kruti}" if inj_kruti else ""
            remove_highlight(p14.runs[25])

        # Dynamic Injury vs Death wording in P14 (Runs 30..31)
        case_type = str(data.get("case_type") or "Injury").strip().lower()
        if len(p14.runs) > 31:
            if case_type == "death":
                p14.runs[30].text = "ezr"
                p14.runs[31].text = " gksuk"
            else:
                p14.runs[30].text = "?kk;y"
                p14.runs[31].text = ""
            remove_highlight(p14.runs[30])
            remove_highlight(p14.runs[31])

        # 10. Body Paragraph 2 & 3 (P15)
        p15 = paras[15]
        clm_kruti = str(data.get("claimant_name_kruti") or data.get("injured_person_name_kruti") or "").strip()
        if ("claimant_name_kruti" in data or "injured_person_name_kruti" in data) and len(p15.runs) > 1:
            p15.runs[1].text = clm_kruti
            remove_highlight(p15.runs[1])

        if "case_number" in data and len(p15.runs) > 8:
            p15.runs[8].text = str(data["case_number"] or "").strip()
            remove_highlight(p15.runs[8])

        # 11. CC Line at Bottom (P34)
        p34 = paras[34]
        if "insurance_company_cc_line" in data and len(p34.runs) >= 3:
            cc_text = str(data["insurance_company_cc_line"] or "").strip()
            if cc_text:
                cc_text = re.sub(r"^CC:\s*(?:1\.\s*)?", "", cc_text, flags=re.IGNORECASE).strip()
            if cc_text:
                p34.runs[0].text = "CC: 1. "
                p34.runs[1].text = cc_text
                for r in p34.runs[2:]:
                    r.text = ""
            else:
                for r in p34.runs:
                    r.text = ""
            remove_highlight(p34.runs[0])
            remove_highlight(p34.runs[1])

        # Clean trailing tabs/spaces on Thanking You (P29) so it never wraps
        if len(paras) > 29 and len(paras[29].runs) > 0:
            paras[29].runs[0].text = "Thanking You"
            for r in paras[29].runs[1:]:
                r.text = ""

        # Remove trailing empty paragraphs and compact spacer paragraphs for strict 1-page fit
        while len(doc.paragraphs) > 0 and doc.paragraphs[-1].text.strip() == "":
            p = doc.paragraphs[-1]
            p._element.getparent().remove(p._element)
        for idx, p in enumerate(doc.paragraphs):
            pf = p.paragraph_format
            if p.text.strip() == "":
                pf.space_before = Pt(0)
                pf.space_after = Pt(0)
                pf.line_spacing = Pt(5)
            elif 17 <= idx <= 24:
                pf.space_before = Pt(0)
                pf.space_after = Pt(0)
                pf.line_spacing = 1.0
            elif idx in (14, 15, 26, 27, 29, 30, 32):
                pf.space_before = Pt(0)
                pf.space_after = Pt(1)
        for sec in doc.sections:
            sec.footer_distance = Pt(18)
            sec.bottom_margin = Pt(18)

        doc.save(str(output_path))
        return output_path
