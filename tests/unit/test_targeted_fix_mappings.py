"""
Unit & Regression Tests for Targeted Fix:
Missing Claim No., MACT Case No., Subject Mapping, and Unsupported Title Prevention.
Covers all 10 scenarios required by the specification.
"""

import hashlib
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from docx import Document
from extractor.parser import PetitionParser
from integration.field_mapper import map_record_to_template_data
from template_filler.filler import MasterTemplateFiller
from integration.orchestrator import IntegrationOrchestrator
from validator.validator import MASTER_BASELINE_SHA256, PetitionValidator


class TestTargetedFixMappings(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.master_doc_path = REPO_ROOT / "templates" / "master_template.doc"
        cls.working_template_path = REPO_ROOT / "output" / "test_phase2" / "master_template_inspect.docx"
        cls.temp_dir = Path(tempfile.mkdtemp(prefix="test_targeted_fix_"))
        cls.filler = MasterTemplateFiller(cls.working_template_path)
        cls.parser = PetitionParser()

        # Base sample record for Jheetra Menda
        cls.base_record = {
            "petition_record_version": "1.0",
            "source_file": "PETITION COPY_261011_135529.pdf",
            "case": {
                "case_number": None,
                "claim_number": None,
                "court_name": "मोटर दुर्घटना दावा अधिकरण, झाबुआ",
                "court_location": "Jhabua(MADHYA PRADESH)",
                "claim_amount_inr": "15,00,000",
                "confidence": 0.95
            },
            "parties": [
                {
                    "role": "claimant",
                    "name_hindi": "झीतरा पिता वालचंद मेंडा",
                    "name_english": "Jheetra S/o Walchand Menda",
                    "age": 60,
                    "address_line1": "ग्राम भुतखेंडी तहसील रानापुर",
                    "address_line2": "District - Jhabua M.P.",
                    "confidence": 0.95
                },
                {
                    "role": "injured_person",
                    "name_hindi": "झीतरा पिता वालचंद मेंडा",
                    "name_english": "Jheetra S/o Walchand Menda",
                    "confidence": 0.95
                },
                {
                    "role": "vehicle_owner",
                    "name_hindi": "नरसिंह पिता गोवर्धन डामोर",
                    "name_english": "Narsingh S/o Govardhan Damor",
                    "address_line1": "Gram Buchadungri Tahsil Ranapur",
                    "address_line2": "District - Jhabua M.P.",
                    "confidence": 0.95
                },
                {
                    "role": "insurance_company",
                    "name_english": "Bajaj Allianz General Insurance Co. Ltd.",
                    "name_kruti_dev": "ctkt ,yhkbal TkUkjy ba’;ksjsal dEiuh fy-",
                    "cc_line": "CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.",
                    "policy_number": None,
                    "confidence": 0.95
                }
            ],
            "vehicle": {
                "registration_number": "MP-45-ZK-7118",
                "confidence": 0.98
            },
            "accident": {
                "date": "04/06/2026",
                "crime_number": "310/2026",
                "confidence": 0.95
            }
        }

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def test_01_mact_case_number_blank_when_unassigned(self):
        """Scenario 1: MACT case number is blank/unassigned in petition header -> remains null and blank."""
        # Test parser with blank header variants
        blank_headers = [
            [(1, "MACC प्रकरण क्रमांक       /26\nन्यायालय मोटर दुर्घटना दावा अधिकरण")],
            [(1, "क्लेम प्रकरण क्र०.........../26\nन्यायालय मोटर दुर्घटना दावा अधिकरण")],
            [(1, "आवेदन-पत्र अंतर्गत धारा 166 मोटर दुर्घटना दावा अधिकरण\nजिला झाबुआ")]
        ]
        for header in blank_headers:
            case_info = self.parser._extract_case_details(header)
            self.assertIsNone(case_info["case_number"], f"Expected None for header: {header[0][1]}")

        # Test field mapping
        tdata, meta = map_record_to_template_data(self.base_record)
        self.assertEqual(tdata["case_number"], "")
        self.assertIn("case_number", meta["blank_fields"])

    def test_02_insurance_claim_number_absent(self):
        """Scenario 2: Insurance claim number is absent in petition -> mapped as blank."""
        tdata, meta = map_record_to_template_data(self.base_record)
        self.assertEqual(tdata["claim_number"], "")
        self.assertIn("claim_number", meta["blank_fields"])

    def test_03_policy_number_exists_but_claim_number_absent(self):
        """Scenario 3: Policy number exists, but claim number is absent -> claim_number MUST remain blank."""
        record_with_policy = dict(self.base_record)
        record_with_policy["parties"] = [
            p if p["role"] != "insurance_company" else {**p, "policy_number": "3397/03061943/000/00"}
            for p in self.base_record["parties"]
        ]

        tdata, meta = map_record_to_template_data(record_with_policy)
        self.assertEqual(tdata["claim_number"], "", "Policy number must NOT populate claim_number field")
        self.assertIn("claim_number", meta["blank_fields"])
        
        # Verify audit note captures policy_number_present without copying it
        unresolved = [u for u in meta["unresolved_review_fields"] if u.get("field") == "claim_number"]
        self.assertTrue(len(unresolved) > 0)
        self.assertEqual(unresolved[0].get("policy_number_present"), "3397/03061943/000/00")

    def test_04_fir_number_does_not_populate_claim_number(self):
        """Scenario 4: FIR/Crime number exists -> must NOT populate claim_number or case_number."""
        self.assertEqual(self.base_record["accident"]["crime_number"], "310/2026")
        tdata, meta = map_record_to_template_data(self.base_record)
        self.assertNotEqual(tdata["claim_number"], "310/2026")
        self.assertNotEqual(tdata["case_number"], "310/2026")
        self.assertEqual(tdata["claim_number"], "")
        self.assertEqual(tdata["case_number"], "")

    def test_05_compensation_amount_does_not_populate_claim_number(self):
        """Scenario 5: Compensation amount exists (₹15,00,000) -> must NOT populate claim_number."""
        self.assertEqual(self.base_record["case"]["claim_amount_inr"], "15,00,000")
        tdata, meta = map_record_to_template_data(self.base_record)
        self.assertNotIn("15,00,000", tdata["claim_number"])
        self.assertEqual(tdata["claim_number"], "")

    def test_06_claimant_name_mapped_without_unsupported_title(self):
        """Scenario 6: Claimant name is correctly mapped without unsupported title (no 'श्रीमति')."""
        tdata, meta = map_record_to_template_data(self.base_record)
        out_docx = self.temp_dir / "test_no_title.docx"
        self.filler.fill_letter(tdata, out_docx)

        doc = Document(str(out_docx))
        p13_text = doc.paragraphs[13].text
        p14_text = doc.paragraphs[14].text

        # Verify no 'श्रीमति' (Kruti Dev 'Jhefr') precedes male claimant Jheetra Menda
        self.assertNotIn("Jhefr", p13_text, "Unsupported title 'Jhefr' (श्रीमति) must not be present in paragraph 13")
        self.assertNotIn("Jhefr", [r.text for r in doc.paragraphs[13].runs])
        # Kruti Dev encoding for 'झीतरा पिता वालचंद मेंडा' is '>hrjk firk okypan esaMk'
        self.assertIn(">hrjk firk okypan esaMk", p13_text)
        self.assertIn(">hrjk firk okypan esaMk", p14_text)

    def test_07_subject_line_follows_master_template_mapping(self):
        """Scenario 7: Subject line preserves template's exact wording and mapping (no claimant/amount placeholder)."""
        doc = Document(str(self.working_template_path))
        p7 = doc.paragraphs[7]
        # P7 is: 'fo"k; % eks nq nk vf/k u- \t%  0000/2026' -> 'विषय : मो दु दा अधि न. : 0000/2026'
        self.assertIn("fo\"k;", p7.text)
        self.assertIn("eks nq nk vf/k", p7.text)

        # After filling with blank case number:
        tdata, meta = map_record_to_template_data(self.base_record)
        out_docx = self.temp_dir / "test_subject_line.docx"
        self.filler.fill_letter(tdata, out_docx)

        filled_doc = Document(str(out_docx))
        filled_p7 = filled_doc.paragraphs[7]
        self.assertNotIn("0000/2026", filled_p7.text)
        self.assertNotIn("None", filled_p7.text)
        self.assertNotIn("Unknown", filled_p7.text)

    def test_08_missing_fields_remain_blank_without_layout_shift(self):
        """Scenario 8: Missing fields remain blank without shifting layout or corrupting paragraph count."""
        tdata, meta = map_record_to_template_data(self.base_record)
        out_docx = self.temp_dir / "test_layout_shift.docx"
        self.filler.fill_letter(tdata, out_docx)

        doc = Document(str(out_docx))
        self.assertEqual(len(doc.paragraphs), 33, "Paragraph count must remain exactly 33")

        # Verify no forbidden dummy strings in filled docx
        full_text = "\n".join(p.text for p in doc.paragraphs)
        forbidden = ["Mr. Hare Singh", "Gularjhiri, Kunj Road", "0000/2026", "3397321970", "None", "Unknown"]
        for f in forbidden:
            self.assertNotIn(f, full_text)

    def test_09_generated_letter_one_page_with_signature_and_cc(self):
        """Scenario 9: Generated letter remains exactly one page with signature block and CC line on page 1."""
        out_dir = self.temp_dir
        orch = IntegrationOrchestrator(
            master_docx_template=self.working_template_path,
            output_dir=out_dir
        )
        res = orch.generate_letter_from_record(self.base_record, output_stem="test_one_page_audit")
        self.assertEqual(res["page_count_word_com"], 1)
        self.assertEqual(res["page_count_pdf"], 1)
        self.assertTrue(res["is_single_page"])

        # Check signature and CC line
        doc = Document(res["generated_docx"])
        self.assertIn("BANGAR ASSOCIATE", doc.paragraphs[30].text)
        self.assertIn("CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.", doc.paragraphs[32].text)

    def test_10_master_template_sha256_unchanged(self):
        """Scenario 10: Original master-template SHA-256 hash remains unaltered and pristine."""
        with open(self.master_doc_path, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest().upper()
        self.assertEqual(h, MASTER_BASELINE_SHA256, f"Master template modified! Hash is {h}")


if __name__ == "__main__":
    unittest.main()
