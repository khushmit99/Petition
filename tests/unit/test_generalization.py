"""
PETITION-automation — Universal Generalization & Robustness Test Suite
Validates universal pipeline behavior across synthetic and diverse petition layouts:
1. Fatal claim (claimant heir != deceased injured person)
2. Dual-role opponent (driver and vehicle owner are the same person)
3. Corporate/firm vehicle owner (M/s firm name)
4. Opponent order inversion (Owner Opponent 1, Driver Opponent 2)
5. Missing driver/owner with dots -> preserved as None/blank without guessing
6. Unassigned MACT case numbers (/2026) -> preserved as None/blank
7. Strict field separation: Claim No != Policy No != FIR No != Claim Amount
8. Insurer branch conflict across pages -> flagged for review, CC line blank
9. Conflicting vehicle registration -> flagged for review, registration blank
10. Universal amount parser across varied values (15L, 25L, 50L, 1Cr)
11. Universal phonetic transliteration without individual name dictionary lookup
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from extractor.parser import PetitionParser, parse_hindi_amount
from integration.field_mapper import map_record_to_template_data
from utils.transliteration import transliterate_hindi_name, transliterate_word


class TestUniversalGeneralization(unittest.TestCase):
    def setUp(self):
        self.parser = PetitionParser()

    def test_01_fatal_claim_claimant_different_from_deceased(self):
        """Claimant is legal heir, deceased injured person is separate party."""
        pages = [
            (1, """
माननीय मोटर दुर्घटना दावा अधिकरण, इंदौर
1. सुनीता बाई पति स्व. रमेश वर्मा, आयु 42 वर्ष
विरूद्ध
1. चालक: दिनेश पिता मोहनलाल
2. स्वामी: सुरेश पिता सोहनलाल
3. नेशनल इंश्योरेंस कम्पनी लिमिटेड
दावा अंतर्गत धारा 166 मोटर यान अधिनियम
मृतक का नाम: रमेश वर्मा पिता हीरालाल
            """)
        ]
        rec = self.parser.parse(pages, "synthetic_fatal_01.pdf")
        parties = {p["role"]: p for p in rec["parties"]}

        self.assertIn("claimant", parties)
        self.assertIn("injured_person", parties)
        self.assertIn("सुनीता बाई", parties["claimant"]["name_hindi"])
        self.assertIn("रमेश वर्मा", parties["injured_person"]["name_hindi"])
        self.assertFalse(parties["injured_person"]["is_same_as_claimant"])

    def test_02_dual_role_driver_and_owner_same_person(self):
        """Opponent is both driver and vehicle owner in a single block."""
        pages = [
            (1, """
माननीय मोटर दुर्घटना दावा अधिकरण, भोपाल
प्रार्थी: राजेश पिता रमेश
विरूद्ध
1. मुकेश पिता कमल, निवासी बैरागढ़, जिला भोपाल (वाहन चालक व स्वामी)
2. चोलमण्डलम् एम एस जनरल इंश्योरेंस कम्पनी लिमिटेड
            """)
        ]
        rec = self.parser.parse(pages, "synthetic_dual_role_02.pdf")
        parties = {p["role"]: p for p in rec["parties"]}

        self.assertIn("driver", parties)
        self.assertIn("vehicle_owner", parties)
        self.assertIn("मुकेश", parties["driver"]["name_hindi"])
        self.assertIn("मुकेश", parties["vehicle_owner"]["name_hindi"])
        self.assertEqual(parties["driver"]["name_hindi"], parties["vehicle_owner"]["name_hindi"])

    def test_03_opponent_order_inversion_owner_first(self):
        """Owner is Opponent 1, Driver is Opponent 2."""
        pages = [
            (1, """
माननीय मोटर दुर्घटना दावा अधिकरण, धार
प्रार्थी: विकास पिता अनिल
विरूद्ध
1. दिलीप पिता सोहन (वाहन मालिक) निवासी पीथमपुर
2. बंशीलाल पिता मोहन (वाहन चालक) निवासी धार
3. टाटा एआईजी जनरल इंश्योरेंस कम्पनी लिमिटेड
            """)
        ]
        rec = self.parser.parse(pages, "synthetic_inverted_order_03.pdf")
        parties = {p["role"]: p for p in rec["parties"]}

        self.assertIn("vehicle_owner", parties)
        self.assertIn("driver", parties)
        self.assertIn("दिलीप", parties["vehicle_owner"]["name_hindi"])
        self.assertIn("बंशीलाल", parties["driver"]["name_hindi"])

    def test_04_missing_parties_placeholder_dots_never_guessed(self):
        """Driver and owner names are dots; system must not guess or invent names."""
        pages = [
            (1, """
माननीय मोटर दुर्घटना दावा अधिकरण, उज्जैन
प्रार्थी: पवन पिता कमल
विरूद्ध
1. चालक: .......................................
2. वाहन स्वामी: -------------------
3. आईसीआईसीआई लम्बार्ड जनरल इंश्योरेंस कम्पनी
            """)
        ]
        rec = self.parser.parse(pages, "synthetic_dots_04.pdf")
        parties = {p["role"]: p for p in rec["parties"]}

        self.assertIn("driver", parties)
        self.assertIn("vehicle_owner", parties)
        self.assertIsNone(parties["driver"]["name_hindi"])
        self.assertIsNone(parties["vehicle_owner"]["name_hindi"])
        self.assertTrue(parties["driver"]["review_flag"])
        self.assertTrue(parties["vehicle_owner"]["review_flag"])

    def test_05_unassigned_mact_case_number_preserved_blank(self):
        """Unassigned case numbers like '/2026' or '... / 2026' must remain None and blank."""
        pages = [
            (1, """
माननीय मोटर दुर्घटना दावा अधिकरण, सीहोर
दावा प्रकरण क्रमांक : ........ / 2026
दिनांक 15/07/2026
प्रार्थी: अमर पिता विजय
विरूद्ध
1. चालक: रोहित पिता सोहन
            """)
        ]
        rec = self.parser.parse(pages, "synthetic_unassigned_case_05.pdf")
        self.assertIsNone(rec["case"]["case_number"])

        template_data, meta = map_record_to_template_data(rec)
        self.assertEqual(template_data["case_number"], "")
        self.assertIn("case_number", meta["blank_fields"])

    def test_06_strict_field_separation(self):
        """Policy number, FIR number, and compensation amount must never substitute for claim number."""
        pages = [
            (1, """
माननीय मोटर दुर्घटना दावा अधिकरण, जबलपुर
दावा प्रकरण क्रमांक : 102/2026
क्षतिपूर्ति राशि रूपये 25,00,000/- अक्षरी पच्चीस लाख रूपये मात्र
पालिसी नम्बर : POL-9988776655
अपराध क्रमांक : 45/2026
प्रार्थी: सोनू पिता मोनू
            """)
        ]
        rec = self.parser.parse(pages, "synthetic_strict_fields_06.pdf")
        self.assertEqual(rec["case"]["case_number"], "102/2026")
        self.assertEqual(rec["case"]["claim_amount_inr"], "25,00,000")
        self.assertEqual(rec["accident"]["crime_number"], "45/2026")
        self.assertIsNone(rec["case"]["claim_number"])

        template_data, meta = map_record_to_template_data(rec)
        self.assertEqual(template_data["claim_number"], "")
        self.assertEqual(template_data["case_number"], "102/2026")

    def test_07_insurer_branch_conflict_detected_and_cc_line_blank(self):
        """Conflicting branch offices across pages must trigger review flag and leave CC line blank."""
        pages = [
            (1, "चोलमण्डलम् एम एस जनरल इंश्योरेंस कम्पनी लिमिटेड, इन्दौर शाखा"),
            (2, "बीमा पालिसी जारीकर्ता कार्यालय: चोलमण्डलम् एम एस, भोपाल मुख्य कार्यालय")
        ]
        rec = self.parser.parse(pages, "synthetic_branch_conflict_07.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        ins = parties.get("insurance_company")

        self.assertIsNotNone(ins)
        self.assertTrue(ins["review_flag"])
        self.assertIn("Indore", ins["branch"])
        self.assertIn("Bhopal", ins["branch"])

        template_data, meta = map_record_to_template_data(rec)
        self.assertEqual(template_data["insurance_company_cc_line"], "")
        self.assertIn("insurance_company_cc_line", meta["blank_fields"])

    def test_08_vehicle_rto_conflict_leaves_registration_blank(self):
        """Multiple distinct valid RTO codes across pages leave registration blank in letter."""
        pages = [
            (1, "दुर्घटनाग्रस्त वाहन क्रमांक MP-11-AB-1234"),
            (2, "पंजीयन क्रमांक MP-44-AB-1234 द्वारा दुर्घटना कारित")
        ]
        rec = self.parser.parse(pages, "synthetic_vehicle_conflict_08.pdf")
        self.assertTrue(rec["vehicle"]["review_flag"])

        template_data, meta = map_record_to_template_data(rec)
        self.assertEqual(template_data["vehicle_registration_number"], "")
        self.assertIn("vehicle_registration_number", meta["blank_fields"])

    def test_09_universal_amount_parsing(self):
        """Universal parser handles varied amount expressions in words and numbers."""
        test_cases = [
            ("क्षतिपूर्ति राशि रूपये 15,00,000/- मात्र", "15,00,000"),
            ("अक्षरी- बीस लाख रूपये", "20,00,000"),
            ("दावा राशि रूपये 2500000/-", "25,00,000"),
            ("अक्षरी- पचास लाख रूपये मात्र", "50,00,000"),
            ("क्षतिपूर्ति राशि अक्षरी एक करोड़ रूपये", "1,00,00,000"),
            ("कुल राशि 75,000 रूपये", "75,000"),
        ]
        for expr, expected in test_cases:
            res = parse_hindi_amount(expr)
            self.assertEqual(res, expected, f"Failed parsing: {expr}")

    def test_10_universal_phonetic_transliteration(self):
        """Phonetic transliterator handles arbitrary Hindi names using linguistic rules."""
        test_names = [
            ("विकास परमार", ["Vikas", "Parmar"]),
            ("संदीप सिंह", ["Sandeep", "Singh"]),
            ("कविता बाई", ["Kavita", "Bai"]),
            ("दिलीप कुमार", ["Dileep", "Dilip"]),
            ("सुनील प्रसाद", ["Suneel", "Prasad"]),
            ("अशोक नगर", ["Ashok", "Nagar"]),
            ("झीतरा मेंडा", ["Jheetra", "Menda"]),
            ("दरियावसिंह", ["Dariyavsingh"]),
        ]
        for hi, expected_matches in test_names:
            out = transliterate_hindi_name(hi)
            matched = any(exp in out for exp in expected_matches)
            self.assertTrue(matched, f"Expected one of {expected_matches} in '{out}' for '{hi}'")


if __name__ == "__main__":
    unittest.main()
