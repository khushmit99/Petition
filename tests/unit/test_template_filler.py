"""
Unit tests for MasterTemplateFiller (Phase 2 Prototype)
Tests run-level substitution with synthetic data and validates layout & pagination.
"""

import os
import sys
import unittest
from pathlib import Path

# Add src to path
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from docx import Document
from template_filler.filler import MasterTemplateFiller


class TestMasterTemplateFiller(unittest.TestCase):
    def setUp(self):
        self.master_docx = REPO_ROOT / "output" / "test_phase2" / "master_template_inspect.docx"
        self.output_dir = REPO_ROOT / "output" / "test_phase2"
        self.output_file = self.output_dir / "synthetic_test_filled.docx"
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.synthetic_data = {
            "recipient_name": "Mr. Suresh Kumar Sharma S/o Ramesh Sharma",
            "recipient_role_label": "(Insured)",
            "letter_date": "15-Oct-2026",
            "recipient_address_line1": "123, MG Road, Vijay Nagar",
            "recipient_address_line2": "District - Indore(452 010) M.P.",
            "case_number": "1234/2026",
            "vehicle_registration_number": "MP-09-AB-1234",
            "accident_date": "25/12/2025",
            "claim_number": "CLM987654321",
            "court_location": "Indore(MADHYA PRADESH)",
            # Synthetic Kruti Dev string for HDFC ERGO:
            "insurance_company_name_kruti": ",,p-Mh-,Q-lh- bjxks TkUkjy ba’;ksjsal dEiuh fy-",
            # Synthetic Kruti Dev string for Injured person:
            "injured_person_name_kruti": "Jhefr xhrk ckbZ ifr lqjs'k",
            "insurance_company_cc_line": "H.D.F.C. ERGO General Insurance Ltd., Indore branch."
        }

    def test_fill_letter_substitutes_all_fields(self):
        filler = MasterTemplateFiller(self.master_docx)
        result_path = filler.fill_letter(self.synthetic_data, self.output_file)

        self.assertTrue(result_path.exists())
        doc = Document(str(result_path))

        # Check paragraph count: 33 content paragraphs preserved (trailing empty paragraphs stripped for 1-page guard)
        self.assertEqual(len(doc.paragraphs), 33)

        # Check Recipient line 1
        p3 = doc.paragraphs[3]
        self.assertIn("Mr. Suresh Kumar Sharma S/o Ramesh Sharma (Insured)", p3.text)
        self.assertIn("15-Oct-2026", p3.text)

        # Check Address lines
        p4 = doc.paragraphs[4]
        self.assertEqual(p4.runs[0].text, "123, MG Road, Vijay Nagar")

        p5 = doc.paragraphs[5]
        self.assertEqual(p5.runs[0].text, "District - Indore(452 010) M.P.")

        # Check Subject line case number
        p7 = doc.paragraphs[7]
        self.assertEqual(p7.runs[6].text, "1234/2026")

        # Check Header vehicle number
        p8 = doc.paragraphs[8]
        self.assertEqual(p8.runs[6].text, "MP-09-AB-1234")

        # Check Header accident date
        p9 = doc.paragraphs[9]
        self.assertEqual(p9.runs[4].text, "25/12/2025")

        # Check Header claim number
        p10 = doc.paragraphs[10]
        self.assertEqual(p10.runs[4].text, "CLM987654321")

        # Check Header court location
        p11 = doc.paragraphs[11]
        self.assertEqual(p11.runs[7].text, "Indore(MADHYA PRADESH)")

        # Check Body paragraph 1
        p13 = doc.paragraphs[13]
        self.assertIn(",,p-Mh-,Q-lh- bjxks", p13.runs[1].text)
        self.assertEqual(p13.runs[11].text, "MP-09-AB-1234")
        self.assertEqual(p13.runs[15].text, "25/12/2025")
        self.assertEqual(p13.runs[21].text, "Jhefr xhrk ckbZ ifr lqjs'k")

        # Check Body paragraph 2 (Injured name)
        p14 = doc.paragraphs[14]
        self.assertEqual(p14.runs[0].text, "Jhefr xhrk ckbZ ifr lqjs'k")

        # Check Body paragraph 3 (Case number)
        p15 = doc.paragraphs[15]
        self.assertEqual(p15.runs[1].text, "1234/2026")

        # Check CC line
        p32 = doc.paragraphs[32]
        self.assertEqual(p32.runs[2].text, "H.D.F.C. ERGO General Insurance Ltd., Indore branch.")

        # Ensure no other runs in collapsed groups retain old text
        self.assertEqual(p3.runs[7].text, "")
        self.assertEqual(p3.runs[8].text, "")
        self.assertEqual(p3.runs[9].text, "")
        self.assertEqual(p5.runs[1].text, "")
        self.assertEqual(p11.runs[8].text, "")
        self.assertEqual(p11.runs[9].text, "")
        self.assertEqual(p13.runs[2].text, "")
        self.assertEqual(p13.runs[3].text, "")
        self.assertEqual(p32.runs[3].text, "")

    def test_original_master_doc_untouched(self):
        # Baseline SHA256 of templates/master_template.doc
        import hashlib
        orig_doc = REPO_ROOT / "templates" / "master_template.doc"
        with open(orig_doc, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest().upper()
        self.assertEqual(h, "D16F9F626B2E970A5ABAE1973986B94DBA056E27F04393A7B4304D8C80782620")


if __name__ == "__main__":
    unittest.main()
