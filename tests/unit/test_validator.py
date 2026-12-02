"""
Unit tests for PetitionValidator (VALIDATION.md QA-01 to QA-10).
"""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from docx import Document
from validator.validator import MASTER_BASELINE_SHA256, PetitionValidator


class TestPetitionValidator(unittest.TestCase):

    def setUp(self):
        self.master_doc = Path("templates/master_template.doc")

    def test_qa_07_master_template_hash(self):
        res = PetitionValidator.validate_master_template_hash(self.master_doc)
        self.assertTrue(res.passed)
        self.assertEqual(res.metadata["calculated_sha256"], MASTER_BASELINE_SHA256)

    def test_schema_validation_valid_record(self):
        sample_record = {
            "source_file": "test.pdf",
            "case": {"case_number": "123"},
            "vehicle": {"registration_number": "MP-09-AB-1234"},
            "accident": {"date": "01/01/2026"},
            "parties": [
                {"role": "claimant", "name_hindi": "सुरेश", "confidence": 0.95},
                {"role": "vehicle_owner", "name_english": "Ramesh", "confidence": 0.90},
                {"role": "insurance_company", "name_kruti_dev": "chola", "confidence": 0.95}
            ],
            "extraction_report": {"overall_confidence": 0.93, "requires_human_review": False}
        }
        res = PetitionValidator.validate_petition_record(sample_record)
        self.assertTrue(res.passed)
        self.assertFalse(res.metadata["requires_human_review"])

    def test_schema_validation_missing_key(self):
        invalid_record = {
            "source_file": "test.pdf",
            "case": {},
            # Missing vehicle, accident, parties, extraction_report
        }
        res = PetitionValidator.validate_petition_record(invalid_record)
        self.assertFalse(res.passed)
        issue_ids = [i.check_id for i in res.issues]
        self.assertIn("SCHEMA-02", issue_ids)

    def test_review_flag_detection(self):
        record_with_review = {
            "source_file": "test.pdf",
            "case": {},
            "vehicle": {"registration_number": "", "review_flag": True, "notes": "Conflicting OCR"},
            "accident": {},
            "parties": [],
            "extraction_report": {"overall_confidence": 0.70, "requires_human_review": True}
        }
        res = PetitionValidator.validate_petition_record(record_with_review)
        self.assertTrue(res.passed)  # warnings only
        self.assertTrue(res.metadata["requires_human_review"])
        issue_ids = [i.check_id for i in res.issues]
        self.assertIn("REV-01", issue_ids)
        self.assertIn("REV-00", issue_ids)

    def test_qa_05_dummy_placeholder_rejection(self):
        # Create temporary docx with dummy text
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_docx = Path(tmpdir) / "test_dummy_val.docx"
            doc = Document()
            doc.add_paragraph("This is a letter for Mr. Hare Singh regarding case 0000/2026.")
            doc.save(str(temp_docx))

            res = PetitionValidator.validate_output_letter(docx_path=temp_docx, pdf_path=None)
            self.assertFalse(res.passed)
            dummy_issues = [i for i in res.issues if i.check_id == "QA-05"]
            self.assertGreaterEqual(len(dummy_issues), 1)

    def test_qa_04_yellow_highlight_rejection(self):
        from docx.enum.text import WD_COLOR_INDEX
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_docx = Path(tmpdir) / "test_highlight_val.docx"
            doc = Document()
            p = doc.add_paragraph("Important notice: ")
            r = p.add_run("Instructional text")
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            doc.save(str(temp_docx))

            res = PetitionValidator.validate_output_letter(docx_path=temp_docx, pdf_path=None)
            self.assertFalse(res.passed)
            hl_issues = [i for i in res.issues if i.check_id == "QA-04"]
            self.assertEqual(len(hl_issues), 1)


if __name__ == "__main__":
    unittest.main()
