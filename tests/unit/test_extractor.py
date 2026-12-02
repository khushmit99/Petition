"""
Unit & Integration Tests for Phase 3 PDF Petition Extractor
Tests pipeline on samples/petition_copy_19.pdf and samples/petition_copy_5_1.pdf.
Verifies role separation, field extraction, transliteration, confidence scoring,
and adherence to the no-guessing policy.
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from extractor.pipeline import ExtractionPipeline


class TestPetitionExtractor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples_dir = REPO_ROOT / "samples"
        cls.output_dir = REPO_ROOT / "output" / "test_phase3"
        cls.pipeline = ExtractionPipeline(cls.output_dir)

        cls.p19_path = cls.samples_dir / "petition_copy_19.pdf"
        cls.p5_1_path = cls.samples_dir / "petition_copy_5_1.pdf"

        # Process both
        cls.record19 = cls.pipeline.process_pdf(cls.p19_path)
        cls.record5_1 = cls.pipeline.process_pdf(cls.p5_1_path)

    def test_petition_19_extraction(self):
        rec = self.record19
        case = rec["case"]
        veh = rec["vehicle"]
        acc = rec["accident"]
        parties = {p["role"]: p for p in rec["parties"]}

        # 1. Vehicle & Accident
        self.assertIn("MP-45-ZK-7118", veh["registration_number"])
        self.assertEqual(acc["date"], "04/06/2026")
        self.assertEqual(case["court_location"], "Jhabua(MADHYA PRADESH)")

        # 2. Claimant
        self.assertIn("claimant", parties)
        self.assertIn("झीतरा", parties["claimant"]["name_hindi"])
        self.assertIn("Jheetra", parties["claimant"]["name_english"])

        # 3. Injured Person
        self.assertIn("injured_person", parties)
        self.assertIn("Jheetra", parties["injured_person"]["name_english"])
        self.assertTrue(parties["injured_person"]["is_same_as_claimant"])

        # 4. Driver
        self.assertIn("driver", parties)
        self.assertIn("दरियावसिंह", parties["driver"]["name_hindi"])
        self.assertIn("Dariyavsingh", parties["driver"]["name_english"])

        # 5. Vehicle Owner
        self.assertIn("vehicle_owner", parties)
        self.assertIn("नरसिंह", parties["vehicle_owner"]["name_hindi"])
        self.assertIn("Narsingh", parties["vehicle_owner"]["name_english"])

        # 6. Insurer
        self.assertIn("insurance_company", parties)
        self.assertEqual(parties["insurance_company"]["name_english"], "Bajaj Allianz General Insurance Co. Ltd.")
        self.assertIn("CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.", parties["insurance_company"]["cc_line"])

        # 7. Confidence & Evidence
        self.assertGreaterEqual(rec["extraction_report"]["overall_confidence"], 0.80)
        self.assertIsNotNone(parties["claimant"]["source_evidence"])

    def test_petition_5_1_extraction_and_no_guessing(self):
        rec = self.record5_1
        case = rec["case"]
        veh = rec["vehicle"]
        acc = rec["accident"]
        parties = {p["role"]: p for p in rec["parties"]}

        # 1. Vehicle & Accident
        self.assertIn("MP-09-PA-0842", veh["registration_number"])
        self.assertEqual(acc["date"], "20/06/2026")
        self.assertEqual(case["court_location"], "Indore(MADHYA PRADESH)")

        # 2. Claimant
        self.assertIn("claimant", parties)
        self.assertIn("धर्मेन्द्र परमार", parties["claimant"]["name_hindi"])
        self.assertIn("Dharmendra Parmar", parties["claimant"]["name_english"])

        # 3. Injured Person
        self.assertIn("injured_person", parties)
        self.assertTrue(parties["injured_person"]["is_same_as_claimant"])

        # 4. Insurer
        self.assertIn("insurance_company", parties)
        self.assertEqual(parties["insurance_company"]["name_english"], "Bajaj Allianz General Insurance Co. Ltd.")

        # 5. No Guessing Check: Driver & Owner names are placeholder dots in petition -> must be None!
        self.assertIn("driver", parties)
        self.assertIsNone(parties["driver"]["name_hindi"], "Driver name was dots in petition; must NOT be guessed")

        self.assertIn("vehicle_owner", parties)
        self.assertIsNone(parties["vehicle_owner"]["name_hindi"], "Owner name was dots in petition; must NOT be guessed")

        # 6. Missing fields flagged for human review
        self.assertTrue(rec["extraction_report"]["requires_human_review"])

    def test_age_clause_corroboration_and_crime_number(self):
        parties = {p["role"]: p for p in self.record19["parties"]}
        self.assertEqual(parties["claimant"]["age"], 60)
        parser = self.pipeline.parser
        sample_page = [(3, "दुर्घटना की रिपोर्ट पुलिस थाना रानापुर में दर्ज की जाकर विपक्षी क्रं0-1 के विरूद्ध अपराध क्रं0-310 / 2026 पंजीबद्ध किया गया।")]
        acc = parser._extract_accident_details(sample_page)
        self.assertEqual(acc["crime_number"], "310/2026")


if __name__ == "__main__":
    unittest.main()
