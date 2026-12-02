"""
Integration Tests for Phase 4: Integration
Tests end-to-end connection from PetitionRecord to MasterTemplateFiller.
Validates synthetic records, missing fields, review flags, and all 3 sample petitions.
Verifies rendered page count is strictly 1 page using Word COM and PyMuPDF.
"""

import hashlib
import json
import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from integration.orchestrator import IntegrationOrchestrator
from integration.field_mapper import map_record_to_template_data
from docx import Document


class TestPhase4Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master_docx = REPO_ROOT / "output" / "test_phase2" / "master_template_inspect.docx"
        cls.output_dir = REPO_ROOT / "output" / "test_phase4"
        cls.output_dir.mkdir(parents=True, exist_ok=True)
        cls.orchestrator = IntegrationOrchestrator(cls.master_docx, cls.output_dir)

    def test_01_synthetic_record_full_mapping(self):
        """Test full pipeline with a complete synthetic PetitionRecord."""
        record = {
            "source_file": "synthetic_full.pdf",
            "case": {
                "case_number": "9876/2026",
                "claim_number": "OG-26-1001-1801-00000001",
                "court_location": "Indore(MADHYA PRADESH)",
                "notice_issue_date": "10/10/2026",
                "filing_date": "05/10/2026"
            },
            "parties": [
                {
                    "role": "vehicle_owner",
                    "name_english": "Mr. Vikram Singh S/o Mohan Singh",
                    "address_line1": "45, Jawahar Marg",
                    "address_line2": "District - Indore(452 001) M.P.",
                    "review_flag": False
                },
                {
                    "role": "injured_person",
                    "name_hindi": "सुरेश कुमार",
                    "review_flag": False
                },
                {
                    "role": "insurance_company",
                    "name_kruti_dev": "ctkt ,yhkbal TkUkjy ba’;ksjsal dEiuh fy-",
                    "cc_line": "CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.",
                    "policy_number": "OG-26-1001-1801-00000001",
                    "review_flag": False
                }
            ],
            "vehicle": {
                "registration_number": "MP-09-XY-9999",
                "review_flag": False
            },
            "accident": {
                "date": "15/08/2026"
            },
            "extraction_report": {
                "overall_confidence": 0.98,
                "requires_human_review": False
            }
        }

        res = self.orchestrator.generate_letter_from_record(record, "test_synthetic_full")
        self.assertEqual(res["status"], "PASS")
        self.assertTrue(res["is_single_page"])
        self.assertEqual(res["page_count_word_com"], 1)

        # Inspect generated docx runs
        doc = Document(res["generated_docx"])
        self.assertEqual(len(doc.paragraphs), 33)
        self.assertIn("Mr. Vikram Singh S/o Mohan Singh (Insured)", doc.paragraphs[3].text)
        self.assertEqual(doc.paragraphs[4].runs[0].text, "45, Jawahar Marg")
        self.assertEqual(doc.paragraphs[7].runs[6].text, "9876/2026")
        self.assertEqual(doc.paragraphs[8].runs[6].text, "MP-09-XY-9999")
        self.assertEqual(doc.paragraphs[9].runs[4].text, "15/08/2026")
        self.assertEqual(doc.paragraphs[10].runs[4].text, "OG-26-1001-1801-00000001")
        self.assertIn("CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.", doc.paragraphs[32].text)

    def test_02_missing_fields_and_no_guessing(self):
        """Test that missing fields are blanked without placeholders or guessing."""
        record = {
            "source_file": "synthetic_missing.pdf",
            "case": {
                "case_number": None,  # Blank on filing
                "court_location": "Jhabua(MADHYA PRADESH)"
            },
            "parties": [
                {
                    "role": "vehicle_owner",
                    "name_english": None,  # Placeholder dots in petition
                    "review_flag": True,
                    "notes": "Vehicle owner dots in petition"
                },
                {
                    "role": "injured_person",
                    "name_hindi": "दिनेश",
                    "review_flag": False
                },
                {
                    "role": "insurance_company",
                    "name_kruti_dev": "ctkt ,yhkbal TkUkjy ba’;ksjsal dEiuh fy-",
                    "cc_line": "CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.",
                    "policy_number": None,
                    "review_flag": False
                }
            ],
            "vehicle": {
                "registration_number": "MP-45-AA-1111",
                "review_flag": False
            },
            "accident": {
                "date": "01/01/2026"
            },
            "extraction_report": {
                "overall_confidence": 0.85,
                "requires_human_review": True
            }
        }

        res = self.orchestrator.generate_letter_from_record(record, "test_synthetic_missing")
        self.assertEqual(res["status"], "PASS")
        self.assertTrue(res["is_single_page"])

        doc = Document(res["generated_docx"])
        # Recipient name should be blank (not dummy 'Mr. Hare Singh')
        self.assertEqual(doc.paragraphs[3].runs[0].text, "")
        self.assertEqual(doc.paragraphs[4].runs[0].text, "")
        # Case number should be blank (not dummy '0000/2026')
        self.assertEqual(doc.paragraphs[7].runs[6].text, "")
        self.assertEqual(doc.paragraphs[15].runs[1].text, "")
        # Claim number should be blank (not dummy '3397321970')
        self.assertEqual(doc.paragraphs[10].runs[4].text, "")

    def test_03_sample_petition_19_integration(self):
        """Test integration with real sample petition_copy_19."""
        json_path = REPO_ROOT / "output" / "test_phase3" / "petition_copy_19_record.json"
        with open(json_path, "r", encoding="utf-8") as f:
            record = json.load(f)

        res = self.orchestrator.generate_letter_from_record(record, "petition_copy_19")
        self.assertEqual(res["status"], "PASS")
        self.assertTrue(res["is_single_page"])
        self.assertEqual(res["page_count_word_com"], 1)

        doc = Document(res["generated_docx"])
        # Owner Narsingh
        self.assertIn("Narsingh", doc.paragraphs[3].text)
        # Vehicle MP-45-ZK-7118
        self.assertEqual(doc.paragraphs[8].runs[6].text, "MP-45-ZK-7118")
        # Accident Date 04/06/2026
        self.assertEqual(doc.paragraphs[9].runs[4].text, "04/06/2026")
        # Insurer CC line
        self.assertIn("CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.", doc.paragraphs[32].text)

    def test_04_sample_petition_5_1_integration(self):
        """Test integration with real sample petition_copy_5_1 (owner name dots -> blank recipient)."""
        json_path = REPO_ROOT / "output" / "test_phase3" / "petition_copy_5_1_record.json"
        with open(json_path, "r", encoding="utf-8") as f:
            record = json.load(f)

        res = self.orchestrator.generate_letter_from_record(record, "petition_copy_5_1")
        self.assertEqual(res["status"], "PASS")
        self.assertTrue(res["is_single_page"])
        self.assertEqual(res["page_count_word_com"], 1)

        doc = Document(res["generated_docx"])
        # Recipient is blank because owner was placeholder dots in petition
        self.assertEqual(doc.paragraphs[3].runs[0].text, "")
        # Vehicle MP-09-PA-0842
        self.assertEqual(doc.paragraphs[8].runs[6].text, "MP-09-PA-0842")
        # Accident date 20/06/2026
        self.assertEqual(doc.paragraphs[9].runs[4].text, "20/06/2026")

    def test_05_sample_23362_petition_integration(self):
        """
        Test integration with real sample 23362_petition.
        Mandatory Requirements 4 & 5:
        - Vehicle registration is ambiguous across pages -> LEFT BLANK in letter.
        - Insurer branch discrepancy (Indore vs Bhopal) -> CC line LEFT BLANK in letter.
        - Case number blank on filing -> LEFT BLANK in letter.
        - Recipient is vehicle owner Arjun S/o Keramsingh Mandloi.
        """
        json_path = REPO_ROOT / "output" / "test_phase3" / "23362_petition_record.json"
        with open(json_path, "r", encoding="utf-8") as f:
            record = json.load(f)

        res = self.orchestrator.generate_letter_from_record(record, "23362_petition")
        self.assertEqual(res["status"], "PASS")
        self.assertTrue(res["is_single_page"])
        self.assertEqual(res["page_count_word_com"], 1)

        # Audit review fields
        self.assertTrue(res["requires_human_review"])
        review_fields = [f["field"] for f in res["unresolved_review_fields"]]
        self.assertIn("vehicle.registration_number", review_fields)
        self.assertIn("insurance_company.cc_line", review_fields)

        doc = Document(res["generated_docx"])
        # Recipient: Arjun S/o Keramsingh Mandloi (Insured)
        self.assertIn("Arjun S/o Keramsingh Mandloi (Insured)", doc.paragraphs[3].text)
        # Vehicle registration: MUST BE BLANK (unresolved review flag)
        self.assertEqual(doc.paragraphs[8].runs[6].text, "", "Unresolved registration must be blank per Requirement 4 & 5")
        self.assertEqual(doc.paragraphs[13].runs[11].text, "", "Body vehicle registration must be blank")
        # Case number: MUST BE BLANK (not assigned on filing)
        self.assertEqual(doc.paragraphs[7].runs[6].text, "", "Blank case number must not be guessed")
        # CC line: MUST BE BLANK (unresolved branch discrepancy between Indore and Bhopal)
        if len(doc.paragraphs) > 32:
            self.assertEqual(doc.paragraphs[32].text.strip(), "", "Branch discrepancy must leave CC line blank without invention")
        else:
            self.assertEqual(len(doc.paragraphs), 32, "CC line cleanly omitted when branch is unresolved")

    def test_06_master_template_doc_integrity(self):
        """Ensure original templates/master_template.doc remains bit-for-bit identical."""
        orig_doc = REPO_ROOT / "templates" / "master_template.doc"
        with open(orig_doc, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest().upper()
        self.assertEqual(h, "D16F9F626B2E970A5ABAE1973986B94DBA056E27F04393A7B4304D8C80782620")


if __name__ == "__main__":
    unittest.main()
