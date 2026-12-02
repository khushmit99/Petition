"""
Unit & Round-Trip Integration Tests for Universal Claimant Extraction
and Two-Stage Excel-First Workflow.
"""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from docx import Document
from openpyxl import load_workbook

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from extractor.parser import (
    INSURER_LOOKUP,
    PetitionParser,
    combine_item01_item02_names,
    extract_multiline_address,
    sanitize_hindi_party_name,
    strip_party_form_labels,
)
from integration.field_mapper import map_record_to_template_data
from utils.transliteration import transliterate_hindi_name
from production.cli import _run_extract_to_excel, build_excel_cli_parser
from production.excel_workflow import (
    DEFAULT_EXCEL_OUTPUT_PATH,
    DEFAULT_RUN_DIR,
    MASTER_COLUMNS,
    ensure_user_folders,
    extract_to_excel,
    generate_from_excel,
)
from template_filler.filler import MasterTemplateFiller
from utils.kruti_dev import unicode_to_kruti_dev
from validator.validator import MASTER_BASELINE_SHA256, PetitionValidator


class TestUniversalClaimantAndExcelWorkflow(unittest.TestCase):
    def setUp(self):
        self.parser = PetitionParser()
        self.temp_dir = Path(tempfile.mkdtemp(prefix="test_excel_wf_"))

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_01_single_claimant_without_explicit_label(self):
        """Title block between Court header and विरूद्ध without प्रार्थी/आवेदक label."""
        pages = [
            (1, """
न्यायालय श्रीमान मोटर दुर्घटना दावा अधिकरण, धार (म.प्र.)
दावा प्रकरण क्रमांक : 112/2026
कमल पिता मोहन, आयु 34 वर्ष, निवासी ग्राम पीथमपुर, जिला धार
विरूद्ध
1. चालक: सुरेश पिता रामू
2. वाहन स्वामी: दिनेश पिता कल्लू, निवासी धामनोद, जिला धार
3. बजाज एलायंस जनरल इंश्योरेंस कम्पनी लिमिटेड, इन्दौर
            """)
        ]
        rec = self.parser.parse(pages, "single_no_label.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertIn("claimant", parties)
        self.assertEqual(parties["claimant"]["name_hindi"], "कमल पिता मोहन")
        self.assertEqual(parties["claimant"]["claimant_count"], 1)
        self.assertFalse(parties["claimant"]["has_co_claimants"])

    def test_02_multi_claimant_extracts_primary_and_count(self):
        """Multi-claimant title block (1..7 प्रार्थीगण) extracts Primary Claimant #1 and count=7."""
        pages = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, झाबुआ (म.प्र.)
1. सागरीबाई पति शंभु जाति निनामा, आयु 32 वर्ष, निवासी ग्राम रानापुर, जिला झाबुआ
2. कु. पूजा पिता शंभु, आयु 12 वर्ष
3. कु. राधा पिता शंभु, आयु 10 वर्ष
4. रोहित पिता शंभु, आयु 8 वर्ष
5. मोहित पिता शंभु, आयु 6 वर्ष
6. केसरबाई पति मांगू, आयु 60 वर्ष
7. मांगू पिता रामा, आयु 65 वर्ष
प्रार्थीगण
// विरूद्ध //
1. चालक: मुकेश पिता रमेश
2. वाहन स्वामी: राकेश पिता सोहन, निवासी मेघनगर, जिला झाबुआ
3. चोलमण्डलम् एम एस जनरल इंश्योरेंस कम्पनी लिमिटेड
            """)
        ]
        rec = self.parser.parse(pages, "multi_claimant.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertIn("claimant", parties)
        self.assertEqual(parties["claimant"]["name_hindi"], "सागरीबाई पति शंभु जाति निनामा")
        self.assertEqual(parties["claimant"]["claimant_count"], 7)
        self.assertTrue(parties["claimant"]["has_co_claimants"])
        self.assertEqual(parties["claimant"]["co_claimants_suffix"], "व अन्य")
        self.assertEqual(rec["extraction_report"]["claimant_count"], 7)
        self.assertTrue(rec["extraction_report"]["has_co_claimants"])

    def test_03_combined_driver_owner_role(self):
        """Combined (वाहन चालक व मालिक) role populates both vehicle_owner and driver."""
        pages = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, रतलाम
पवित्राबाई पति झोकिल नाथ, निवासी करमदी, जिला रतलाम
विरूद्ध
1. राजेश पिता भेरूलाल, निवासी सैलाना, जिला रतलाम (वाहन चालक व मालिक)
2. यूनाइटेड इंडिया इंश्योरेंस कम्पनी लिमिटेड, रतलाम
            """)
        ]
        rec = self.parser.parse(pages, "combined_role.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertIn("driver", parties)
        self.assertIn("vehicle_owner", parties)
        self.assertEqual(parties["driver"]["name_hindi"], "राजेश पिता भेरूलाल")
        self.assertEqual(parties["vehicle_owner"]["name_hindi"], "राजेश पिता भेरूलाल")
        self.assertTrue(parties["driver"]["is_combined_driver_owner"])
        self.assertTrue(parties["vehicle_owner"]["is_combined_driver_owner"])
        self.assertTrue(rec["extraction_report"]["combined_driver_owner"])

    def test_04_cover_letter_corroboration_with_hindi_petition(self):
        """Cover letter corroborates case/vehicle/court while Hindi petition remains source of truth."""
        pages = [
            (1, """
यूनाइटेड इंडिया इंश्योरेंस कंपनी लिमिटेड
विषय : प्रकरण क्रमांक: 230/26, न्यायालय: RATLAM पेशी दिनांक: 14/10/2026
प्रकरण टाइटल: PAVITRA BAI X RAJESH वाहन क्रमांक: MP43ZH6039 दुर्घटना दिनांक :14-12-2025
आपको संदर्भित प्रकरण में न्यायालय के समक्ष कंपनी के बचाव का पक्ष रखने के लिए नियुक्त किया गया है।
            """),
            (2, """
न्यायालय श्रीमान मोटर दुर्घटना दावा अधिकरण, रतलाम
पवित्राबाई पति झोकिल नाथ, निवासी ग्राम करमदी, जिला रतलाम
विरूद्ध
1. राजेश पिता भेरूलाल, निवासी सैलाना, जिला रतलाम (वाहन चालक व मालिक)
2. यूनाइटेड इंडिया इंश्योरेंस कम्पनी लिमिटेड
आवेदन पत्र अंतर्गत धारा 166
आहत व्यक्ति का नाम: पवित्राबाई पति झोकिल नाथ
दिनांक 14/12/2025 को दुर्घटना हुई।
            """)
        ]
        rec = self.parser.parse(pages, "cover_plus_petition.pdf")
        self.assertEqual(rec["case"]["case_number"], "230/26")
        self.assertEqual(rec["vehicle"]["registration_number"], "MP-43-ZH-6039")
        self.assertTrue(rec["extraction_report"]["cover_letter"]["detected"])
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertEqual(parties["claimant"]["name_hindi"], "पवित्राबाई पति झोकिल नाथ")

    def test_05_excel_round_trip_edit_and_generate_1_page(self):
        """
        Round-trip: extract_to_excel -> user edits Claim_No and Injured_Person_Name_Hindi
        and sets Review_Status=APPROVED -> generate_from_excel -> verify 1-page DOCX/PDF
        and Kruti Dev encoding + master template SHA-256 unchanged.
        """
        sample_pdf = REPO_ROOT / "samples" / "petition_copy_19.pdf"
        cache_dir = REPO_ROOT / "output" / "test_phase3"
        if not sample_pdf.exists() or not (cache_dir / "petition_copy_19_record.json").exists():
            self.skipTest("Sample PDF or cached record not available.")

        excel_path = self.temp_dir / "Master_Review.xlsx"
        stage_a = extract_to_excel(
            pdf_paths=[sample_pdf],
            output_excel_path=excel_path,
            cache_dir=cache_dir,
            extracted_json_dir=self.temp_dir / "extracted_json",
        )
        self.assertTrue(excel_path.exists())
        self.assertEqual(stage_a["total_pdfs"], 1)

        # Verify sheet names & exact 28 columns
        wb = load_workbook(str(excel_path))
        self.assertIn("Petitions_Master", wb.sheetnames)
        self.assertIn("Extraction_Audit", wb.sheetnames)
        ws = wb["Petitions_Master"]
        headers = [ws.cell(row=1, column=i).value for i in range(1, len(MASTER_COLUMNS) + 1)]
        self.assertEqual(headers, MASTER_COLUMNS)

        # Simulate user edits in Excel
        col_idx = {name: i + 1 for i, name in enumerate(MASTER_COLUMNS)}
        ws.cell(row=2, column=col_idx["Review_Status"]).value = "APPROVED"
        ws.cell(row=2, column=col_idx["Claim_No"]).value = "CLM-009876"
        ws.cell(row=2, column=col_idx["MACT_Case_No"]).value = "777/2026"
        ws.cell(row=2, column=col_idx["Injured_Person_Name_Hindi"]).value = "रामू पिता कालू"
        ws.cell(row=2, column=col_idx["Claimant_Name_Hindi"]).value = "रामू पिता कालू"
        wb.save(str(excel_path))

        # Run Stage B (petition_copy_19 has distinct owner and driver -> 2 letters)
        run_dir = self.temp_dir / "stage_b_run"
        stage_b = generate_from_excel(excel_path=excel_path, run_dir=run_dir)
        self.assertEqual(stage_b["generated_count"], 2)
        self.assertEqual(stage_b["master_template_sha256_verified"], MASTER_BASELINE_SHA256)

        for gen_item in stage_b["generated_letters"]:
            self.assertTrue(gen_item["QA_Passed"], f"QA failed: {gen_item['QA_Issues']}")
            self.assertEqual(gen_item["PDF_Page_Count"], 1)

        gen_item = stage_b["generated_letters"][0]

        # Verify edited values in generated DOCX
        doc = Document(gen_item["DOCX_Path"])
        full_text = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("CLM-009876", full_text)
        self.assertIn("777/2026", full_text)
        # Ensure no raw Unicode Devanagari leaked into Kruti Dev body
        self.assertNotRegex(full_text, r"[\u0900-\u097F]")

        # Verify master_template.doc SHA-256
        hash_res = PetitionValidator.validate_master_template_hash(REPO_ROOT / "templates" / "master_template.doc")
        self.assertTrue(hash_res.passed)

    def test_06_date_formats_hyphen_and_dot_normalized(self):
        """Supports DD-MM-YYYY in cover letter and DD.MM.YYYY in Hindi narrative, normalized to DD/MM/YYYY."""
        pages_narrative = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, रतलाम
प्रार्थी: रमेश पिता मोहन
विरूद्ध
1. चालक: दिनेश पिता सोहन
दिनांक 14.12.2025 को प्रार्थीया अपने पति के साथ जा रही थी।
            """)
        ]
        rec1 = self.parser.parse(pages_narrative, "dot_date.pdf")
        self.assertEqual(rec1["accident"]["date"], "14/12/2025")

        pages_cover = [
            (1, """
यूनाइटेड इंडिया इंश्योरेंस कंपनी लिमिटेड
प्रकरण टाइटल: PAVITRA BAI X RAJESH वाहन क्रमांक: MP43ZH6039 दुर्घटना दिनांक : 14-12-2025
कंपनी के बचाव का पक्ष रखने के लिए नियुक्त किया गया है।
            """)
        ]
        rec2 = self.parser.parse(pages_cover, "hyphen_cover.pdf")
        self.assertEqual(rec2["accident"]["date"], "14/12/2025")

    def test_07_blank_page_skipping_before_title_page(self):
        """Skips blank/near-blank Page 2 after cover letter on Page 1 and extracts title block on Page 3."""
        pages = [
            (1, """
यूनाइटेड इंडिया इंश्योरेंस कंपनी लिमिटेड
प्रकरण क्रमांक: 230/26, न्यायालय: RATLAM
प्रकरण टाइटल: KAVITA BAI X SURESH वाहन क्रमांक: MP43ZH6039 दुर्घटना दिनांक : 14-12-2025
कंपनी के बचाव का पक्ष रखने के लिए नियुक्त किया गया है।
            """),
            (2, "   \n  "),
            (3, """
न्यायालय श्रीमान मोटर दुर्घटना दावा अधिकरण, रतलाम
कविताबाई पति गोपाल, निवासी करमदी, जिला रतलाम
विरूद्ध
01. राजेश पिता भेरूलाल, निवासी सैलाना, जिला रतलाम (वाहन चालक)
02. सुरेश पिता मोहन, निवासी रतलाम, जिला रतलाम (वाहन स्वामी)
03. यूनाइटेड इंडिया इंश्योरेंस कम्पनी लिमिटेड
            """)
        ]
        rec = self.parser.parse(pages, "blank_page_skip.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertIn("claimant", parties)
        self.assertEqual(parties["claimant"]["name_hindi"], "कविताबाई पति गोपाल")
        self.assertIn("driver", parties)
        self.assertIn("राजेश", parties["driver"]["name_hindi"])
        self.assertIn("vehicle_owner", parties)
        self.assertIn("सुरेश", parties["vehicle_owner"]["name_hindi"])
        self.assertIn("insurance_company", parties)
        self.assertEqual(parties["insurance_company"]["cc_line"], "CC: 1. United India Insurance Co. Ltd.")

    def test_08_cc_line_no_double_period_without_branch(self):
        """CC line must not end with trailing double period 'Ltd..' when branch is absent."""
        pages = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, रतलाम
प्रार्थी: रमेश पिता मोहन
विरूद्ध
1. यूनाइटेड इंडिया इंश्योरेंस कम्पनी लिमिटेड
            """)
        ]
        rec = self.parser.parse(pages, "cc_punct.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        cc = parties["insurance_company"]["cc_line"]
        self.assertEqual(cc, "CC: 1. United India Insurance Co. Ltd.")
        self.assertFalse(cc.endswith(".."))

    def test_09_devanagari_vehicle_registration_extraction(self):
        """Extracts Devanagari phonetic vehicle numbers and Devanagari digits to XX-00-XX-0000."""
        pages = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, रतलाम
प्रार्थी: रमेश पिता मोहन
विरूद्ध
1. चालक: दिनेश पिता सोहन
दुर्घटना दिनांक 14.12.2025 को वाहन क्र. एम.पी.-43-जेड.एच.-6039 से दुर्घटना हुई।
            """)
        ]
        rec = self.parser.parse(pages, "devanagari_veh.pdf")
        self.assertEqual(rec["vehicle"]["registration_number"], "MP-43-ZH-6039")

        pages2 = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, इन्दौर
प्रार्थी: कमल पिता राम
विरूद्ध
1. चालक: सोहन पिता मोहन
मोटर सायकल क्र. एमपी ०९ सी.डब्ल्यू. १२३४
            """)
        ]
        rec2 = self.parser.parse(pages2, "devanagari_digits_veh.pdf")
        self.assertEqual(rec2["vehicle"]["registration_number"], "MP-09-CW-1234")

    def test_10_expanded_insurers_and_reject_non_insurance_company(self):
        """Detects expanded IRDAI insurers (IFFCO Tokio, SBl OCR typo) and ignores construction companies."""
        pages1 = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, धार
प्रार्थी: रमेश पिता मोहन
विरूद्ध
1. इफ्को टोकियों जनरल इंश्योरेंस कंपनी लिमिटेड, इन्दौर
            """)
        ]
        rec1 = self.parser.parse(pages1, "iffco.pdf")
        parties1 = {p["role"]: p for p in rec1["parties"]}
        self.assertEqual(parties1["insurance_company"]["name_english"], "IFFCO Tokio General Insurance Co. Ltd.")

        pages2 = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, बदनावर
प्रार्थी: कमल पिता मोहन
विरूद्ध
3. SBl जनरल इंशोरेंस कम्पनी लिमिटेड
            """)
        ]
        rec2 = self.parser.parse(pages2, "sbi_ocr.pdf")
        parties2 = {p["role"]: p for p in rec2["parties"]}
        self.assertEqual(parties2["insurance_company"]["name_english"], "SBI General Insurance Co. Ltd.")

        pages3 = [
            (1, """
लीलाराव पति शंकरराव डामोर बनाम हादिरक कंस्ट्रक्शन कंपनी
            """)
        ]
        rec3 = self.parser.parse(pages3, "non_insurer.pdf")
        parties3 = {p["role"]: p for p in rec3["parties"]}
        self.assertNotIn("insurance_company", parties3)

    def test_11_strip_form_labels_and_reject_affidavit_boilerplate(self):
        """Strips statutory form labels and rejects 'मैं प्रार्थी' / 'मे प्रार्थी' as Owner/Driver."""
        pages = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, उज्जैन
पवित्राबाई पति झोकिल नाथ, निवासी करमदी, जिला उज्जैन
विरूद्ध
1. सुरेश पिता मोहन, निवासी उज्जैन (वाहन चालक)
आहत व्यक्ति का नाम व पिता का नाम :: पवित्राबाई पति झोकिल नाथ
सत्यापन
1. मे प्रार्थी रमेश पिता श्री मदन निवासी - ग्राम तकीपुरा शपथपूर्वक कथन करता हूँ।
            """)
        ]
        rec = self.parser.parse(pages, "affidavit_leak.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertNotIn("vehicle_owner", parties)
        self.assertIn("driver", parties)
        self.assertEqual(parties["driver"]["name_hindi"], "सुरेश पिता मोहन")

    def test_12_hindi_month_accident_date_and_reject_impossible_date(self):
        """Supports Hindi month names (14 दिसम्बर 2025) and rejects impossible dates like 24-22-2025."""
        pages = [
            (1, """
यूनाइटेड इंडिया इंश्योरेंस कंपनी लिमिटेड
प्रकरण टाइटल: A X B दुर्घटना दिनांक : 24-22-2025
कंपनी के बचाव का पक्ष रखने के लिए नियुक्त किया गया है।
            """),
            (2, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, रतलाम
प्रार्थी: कमल पिता मोहन
विरूद्ध
1. चालक: दिनेश पिता सोहन
08. दुर्घटना का स्थान, तारीख तथा समय :: 14 दिसम्बर 2025 को शाम 4 बजे
            """)
        ]
        rec = self.parser.parse(pages, "hindi_month_date.pdf")
        self.assertEqual(rec["accident"]["date"], "14/12/2025")

    def test_13_kruti_dev_conversion_all_chars_and_conjuncts(self):
        """Verifies Kruti Dev 010 conversion preserves श, ण, ष, क्ष, त्र, ज्ञ, ड़, ढ़ and matras."""
        self.assertEqual(unicode_to_kruti_dev("रितेश कोकणे"), "fjrs'k dksd.ks")
        self.assertNotIn("\u094D", unicode_to_kruti_dev("क्षत्रिय ज्ञानी श्रमिक"))
        self.assertIn("{k", unicode_to_kruti_dev("क्ष"))
        self.assertIn("=k", unicode_to_kruti_dev("त्र"))
        self.assertIn("K", unicode_to_kruti_dev("ज्ञ"))
        self.assertIn("M+", unicode_to_kruti_dev("बड़वानी"))
        self.assertIn("<+", unicode_to_kruti_dev("गढ़"))
        self.assertIn("\"k", unicode_to_kruti_dev("षष्ठी"))
        self.assertEqual(unicode_to_kruti_dev("झीतरा पिता वालचंद मेंडा"), ">hrjk firk okypan esaMk")

    def test_14_item_01_02_distinct_from_title_claimant_death_and_minor(self):
        """Extracts Injured/Deceased from Items 01-02 and Claimant from title block, detecting Death vs Injury."""
        pages = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, इन्दौर
श्रीमती आरती पति रितेश कोकणे, निवासी इन्दौर, जिला इन्दौर
विरूद्ध
1. चालक: प्रवीण पिता रामेश्वर दावड़े, निवासी इन्दौर
01- मृतक का नाम : रितेश
02- मृतक के पिता का नाम : राधेश्याम कोकणे
            """)
        ]
        rec = self.parser.parse(pages, "death_item01_02.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertEqual(parties["claimant"]["name_hindi"], "श्रीमती आरती पति रितेश कोकणे")
        self.assertEqual(parties["injured_person"]["name_hindi"], "रितेश पिता राधेश्याम कोकणे")
        self.assertEqual(parties["injured_person"]["injury_type"], "death")
        self.assertFalse(parties["injured_person"]["is_same_as_claimant"])

    def test_15_bangars_associate_format_injury_and_death(self):
        """Verifies MasterTemplateFiller fills BANGAR'S ASSOCIATE format for both Injury and Death cases."""
        bangars_tpl = REPO_ROOT / "output" / "test_phase2" / "bangars_death_template.docx"
        if not bangars_tpl.exists():
            self.skipTest("bangars_death_template.docx not available")
        filler = MasterTemplateFiller(bangars_tpl)

        for case_type, expected_word in [("Injury", "?kk;y"), ("Death", "ezr gksuk")]:
            out_docx = self.temp_dir / f"test_{case_type}.docx"
            filler.fill_letter({
                "recipient_name": "Praveen S/o Rameshwar Dawade",
                "recipient_role_label": "(Driver)",
                "recipient_address_line1": "81 Chitra Nagar",
                "recipient_address_line2": "District - Indore M.P.",
                "letter_date": "02-Dec-2026",
                "case_number": "2602/2026",
                "vehicle_registration_number": "MP-09-AW-0727",
                "accident_date": "23/04/2026",
                "claim_number": "",
                "court_location": "Indore(MADHYA PRADESH)",
                "insurance_company_name_kruti": ";wukbZVsM bafM;k ba”;ksjsal dEiuh fy-",
                "injured_person_name_kruti": "fjrs'k firk jk/ks';ke dksd.ks",
                "claimant_name_kruti": "Jhefr vkjrh ifr fjrs'k dksd.ks",
                "case_type": case_type,
                "insurance_company_cc_line": "CC: 1. United India Insurance Co. Ltd., Indore branch.",
            }, out_docx)
            doc = Document(str(out_docx))
            p14_text = doc.paragraphs[14].text
            p15_text = doc.paragraphs[15].text
            self.assertIn(expected_word, p14_text)
            self.assertIn("fjrs'k firk jk/ks';ke dksd.ks", p14_text)
            self.assertIn("Jhefr vkjrh ifr fjrs'k dksd.ks", p15_text)
            self.assertNotIn("+++++", doc.paragraphs[8].text)

    def test_16_final_polish_rules(self):
        """Verifies court location priority, Macc case no, CWI-823->CW-1823, and label stripping."""
        self.assertEqual(strip_party_form_labels("व पिता का जाम :; पवित्राबाई यति झौकिल नाथ"), "पवित्राबाई यति झौकिल नाथ")

        pages = [
            (1, """
यूनाइटेड इंडिया इंश्योरेंस कंपनी लिमिटेड
मोटर तृतीय पक्ष दावा हब, रेसकोर्स रोड, इन्दौर-452003
विषय : प्रकरण क्रमांक: Macc 363-2026, न्यायालय: RATLAM
प्रकरण टाइटल: PAVITRA X RAJESH वाहन क्रमांक: MPO4CWI823
कंपनी के बचाव का पक्ष रखने के लिए नियुक्त किया गया है।
            """),
            (2, """
न्यायालय श्रीमान मोटर दुर्घटना दावा अधिकरण
स्थान: रतलाम
            """)
        ]
        rec = self.parser.parse(pages, "polish_test.pdf")
        self.assertEqual(rec["case"]["court_location"], "Ratlam(MADHYA PRADESH)")
        self.assertEqual(rec["case"]["case_number"], "363/2026")
        self.assertEqual(rec["vehicle"]["registration_number"], "MP-04-CW-1823")

    def test_17_latin_noise_surname_dedup_bajaj_kruti_and_multiline_address(self):
        """Verifies Latin noise rejection, Item 01/02 surname dedup, Bajaj Kruti Dev, translit variants, and multi-line address."""
        # 1. Latin noise stripping + flag
        clean_n, noisy = sanitize_hindi_party_name("दरियावसिंह पिता ee SHIR")
        self.assertTrue(noisy)
        self.assertNotIn("SHIR", clean_n)
        self.assertNotIn("ee", clean_n)

        # 2. Surname deduplication
        self.assertEqual(
            combine_item01_item02_names("झीतरा मेंडा", "पिता", "वालचंद मेंडा"),
            "झीतरा पिता वालचंद मेंडा",
        )

        # 3. Bajaj Allianz Kruti Dev spelling
        bajaj = next(x for x in INSURER_LOOKUP if x["short_name"] == "bajaj")
        self.assertEqual(bajaj["kruti_dev_name"], "ctkt ,fy;kat TkUkjy ba’;ksjsal dEiuh fy-")

        # 4. Transliteration variants
        self.assertEqual(transliterate_hindi_name("नरसिंह पिता गोर्वधन डामोंर"), "Narsingh S/o Govardhan Damor")
        self.assertEqual(transliterate_hindi_name("अर्जुन पिता केरमसिंह मण्डलोई"), "Arjun S/o Keramsingh Mandloi")
        self.assertEqual(transliterate_hindi_name("संदीप पिता प्रतापसिंह"), "Sandeep S/o Pratapsingh")

        # 5. Multi-line address & Opponent 02 clerical typo cross-verification
        pages = [
            (1, """
न्यायालय मोटर दुर्घटना दावा अधिकरण, झाबुआ
झीतरा पिता वालचंद मेंडा, निवासी रानापुर
विरूद्ध
01) दरियावसिंह पिता हातू डामोर,
निवासी ग्राम बुचाडुंगरी, तहसील रानापुर,
जिला झाबुआ म.प्र. मो. 9876543210 (वाहन चालक)
02) नरसिंह पिता गोर्वधन डामोंर,
निवासी ग्राम बुचाडुंगरी, तहसील रानापुर,
जिला झाबुआ म.प्र. (वाहन चालक)
03) बजाज आलियांज जनरल इंश्योरेंस कम्पनी लिमिटेड, इन्दौर
22. विपक्षी क्रमांक 02 उक्त वाहन का स्वामी है।
01. घायल का नाम : झीतरा मेंडा
02. घायल के पिता का नाम : वालचंद मेंडा
            """)
        ]
        rec = self.parser.parse(pages, "multiline_role_fix.pdf")
        parties = {p["role"]: p for p in rec["parties"]}
        self.assertEqual(parties["injured_person"]["name_hindi"], "झीतरा पिता वालचंद मेंडा")
        self.assertEqual(parties["vehicle_owner"]["name_english"], "Narsingh S/o Govardhan Damor")
        self.assertIn("बुचाडुंगरी", parties["vehicle_owner"]["address_line1"])
        self.assertEqual(parties["vehicle_owner"]["address_line2"], "District - Jhabua (M.P.)")
        self.assertNotIn("9876543210", parties["driver"]["address_line1"])

    def test_18_letter_date_always_today_in_stage_a_and_stage_b_default(self):
        """Verifies Stage A extract_to_excel sets Letter_Date to today and Stage B defaults blank Letter_Date to today."""
        expected_today = datetime.now().strftime("%d-%b-%Y")

        dummy_pdf = self.temp_dir / "old_notice.pdf"
        dummy_pdf.write_bytes(b"%PDF-1.4 dummy notice content")
        cache_dir = self.temp_dir / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached_rec = {
            "source_file": dummy_pdf.name,
            "case": {
                "case_number": None,
                "claim_number": None,
                "court_location": "Indore(MADHYA PRADESH)",
                "notice_issue_date": "24/09/2026",
                "filing_date": "25/09/2026",
                "claim_amount_inr": "10,00,000",
            },
            "vehicle": {"registration_number": "MP-09-PA-0842", "review_flag": False},
            "accident": {"date": "20/06/2026"},
            "parties": [
                {"role": "claimant", "name_hindi": "धर्मेन्द्र परमार पिता रामप्रसाद परमार", "name_english": "Dharmendra Parmar S/o Ramprasad Parmar"},
                {"role": "injured_person", "name_hindi": "धर्मेन्द्र परमार पिता रामप्रसाद परमार", "injury_type": "injury"},
                {
                    "role": "vehicle_owner",
                    "name_hindi": "नरसिंह पिता गोवर्धन डामोर",
                    "name_english": "Narsingh S/o Govardhan Damor",
                    "address_line1": "Gram Buchadungri",
                    "address_line2": "District - Jhabua (M.P.)",
                    "review_flag": False,
                },
                {
                    "role": "insurance_company",
                    "name_english": "Bajaj Allianz General Insurance Co. Ltd.",
                    "name_kruti_dev": "ctkt ,fy;kat TkUkjy ba’;ksjsal dEiuh fy-",
                    "cc_line": "CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.",
                    "review_flag": False,
                },
            ],
            "extraction_report": {"overall_confidence": 0.95, "requires_human_review": False},
        }
        (cache_dir / "old_notice_record.json").write_text(json.dumps(cached_rec, ensure_ascii=False), encoding="utf-8")

        # 1. Field mapper must use today's date rather than old notice_issue_date
        tdata, _ = map_record_to_template_data(cached_rec)
        self.assertEqual(tdata["letter_date"], expected_today)
        self.assertNotEqual(tdata["letter_date"], "24-Sep-2026")

        # 2. Stage A extract_to_excel must write today's date into Letter_Date column
        excel_path = self.temp_dir / "Master_Today.xlsx"
        extract_to_excel(
            pdf_paths=[dummy_pdf],
            output_excel_path=excel_path,
            cache_dir=cache_dir,
            extracted_json_dir=self.temp_dir / "extracted_json",
        )
        wb = load_workbook(str(excel_path))
        ws = wb["Petitions_Master"]
        col_idx = {name: i + 1 for i, name in enumerate(MASTER_COLUMNS)}
        self.assertEqual(ws.cell(row=2, column=col_idx["Letter_Date"]).value, expected_today)

        # 3. Stage B defaults blank Letter_Date in Excel to today's date
        ws.cell(row=2, column=col_idx["Review_Status"]).value = "APPROVED"
        ws.cell(row=2, column=col_idx["Letter_Date"]).value = ""
        wb.save(str(excel_path))

        run_dir = self.temp_dir / "stage_b_today"
        stage_b = generate_from_excel(excel_path=excel_path, run_dir=run_dir)
        self.assertEqual(stage_b["generated_count"], 1)
        doc = Document(stage_b["generated_letters"][0]["DOCX_Path"])
        full_text = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn(expected_today, full_text)

    def test_19_default_folders_empty_input_and_zero_approved_guidance(self):
        """Verifies default folder creation, CLI default paths, empty-input guidance, Stage A guide, and Stage B 0-approved/success banners."""
        # 1. ensure_user_folders auto-creates all 3 folders + note
        created = ensure_user_folders(self.temp_dir)
        self.assertTrue(created["input_dir"].is_dir())
        self.assertTrue(created["excel_dir"].is_dir())
        self.assertTrue(created["letters_dir"].is_dir())
        self.assertTrue(created["readme_note"].is_file())
        self.assertIn("READ-ONLY", created["readme_note"].read_text(encoding="utf-8"))

        # 2. CLI default arguments match expected standard paths
        cli_parser = build_excel_cli_parser()
        ext_args = cli_parser.parse_args(["extract-to-excel"])
        self.assertEqual(Path(ext_args.output), DEFAULT_EXCEL_OUTPUT_PATH)
        gen_args = cli_parser.parse_args(["generate-from-excel"])
        self.assertEqual(Path(gen_args.excel), DEFAULT_EXCEL_OUTPUT_PATH)
        self.assertEqual(Path(gen_args.run_dir), DEFAULT_RUN_DIR)

        # 3. Empty input folder prints friendly Step 1 message without crashing
        empty_in = self.temp_dir / "input_petitions"
        ext_empty_args = cli_parser.parse_args(["extract-to-excel", "--folder", str(empty_in)])
        buf_empty = io.StringIO()
        with contextlib.redirect_stdout(buf_empty):
            _run_extract_to_excel(ext_empty_args)
        out_empty = buf_empty.getvalue()
        self.assertIn("No PDF files found in:", out_empty)
        self.assertIn("input_petitions", out_empty)

        # 4. Stage A prints Step 1 / Step 2 / Step 3 banner; Stage B prints 0-approved reminder, then success folder path
        dummy_pdf = empty_in / "sample_guidance.pdf"
        dummy_pdf.write_bytes(b"%PDF-1.4 dummy")
        cache_dir = self.temp_dir / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached_rec = {
            "source_file": dummy_pdf.name,
            "case": {"court_location": "Indore(MADHYA PRADESH)"},
            "vehicle": {"registration_number": "MP-09-PA-0842", "review_flag": False},
            "accident": {"date": "20/06/2026"},
            "parties": [
                {"role": "claimant", "name_hindi": "धर्मेन्द्र परमार पिता रामप्रसाद परमार", "name_english": "Dharmendra Parmar"},
                {"role": "injured_person", "name_hindi": "धर्मेन्द्र परमार पिता रामप्रसाद परमार", "injury_type": "injury"},
                {
                    "role": "vehicle_owner",
                    "name_hindi": "नरसिंह पिता गोवर्धन डामोर",
                    "name_english": "Narsingh S/o Govardhan Damor",
                    "address_line1": "Gram Buchadungri",
                    "address_line2": "District - Jhabua (M.P.)",
                    "review_flag": False,
                },
                {
                    "role": "insurance_company",
                    "name_english": "Bajaj Allianz General Insurance Co. Ltd.",
                    "name_kruti_dev": "ctkt ,fy;kat TkUkjy ba’;ksjsal dEiuh fy-",
                    "cc_line": "CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.",
                    "review_flag": False,
                },
            ],
            "extraction_report": {"overall_confidence": 0.95, "requires_human_review": False},
        }
        (cache_dir / "sample_guidance_record.json").write_text(json.dumps(cached_rec, ensure_ascii=False), encoding="utf-8")

        out_xlsx = self.temp_dir / "output" / "excel_review" / "Master_Review_Upgraded.xlsx"
        buf_a = io.StringIO()
        with contextlib.redirect_stdout(buf_a):
            res_a = extract_to_excel(
                pdf_paths=[dummy_pdf],
                output_excel_path=out_xlsx,
                cache_dir=cache_dir,
                extracted_json_dir=self.temp_dir / "extracted_json",
            )
        out_a = buf_a.getvalue()
        self.assertIn("STEP 1 (INPUT PDFs):", out_a)
        self.assertIn("STEP 2 (VERIFY IN EXCEL):", out_a)
        self.assertIn("STEP 3 (GENERATE LETTERS):", out_a)
        self.assertIn("APPROVED", out_a)
        self.assertIn("Ctrl + S", out_a)
        self.assertIn("generate-from-excel", res_a["guidance_banner"])

        # Stage B with 0 APPROVED rows prints reminder
        run_dir = self.temp_dir / "output" / "runs" / "latest_letters"
        buf_b0 = io.StringIO()
        with contextlib.redirect_stdout(buf_b0):
            res_b0 = generate_from_excel(excel_path=out_xlsx, run_dir=run_dir)
        out_b0 = buf_b0.getvalue()
        self.assertEqual(res_b0["generated_count"], 0)
        self.assertIn("0 LETTERS GENERATED", out_b0)
        self.assertIn("--include-ready", out_b0)
        self.assertIn(str(out_xlsx.resolve()), out_b0)

        # Mark READY -> APPROVED and re-run Stage B -> prints Final Letters Folder path
        wb = load_workbook(str(out_xlsx))
        ws = wb["Petitions_Master"]
        col_idx = {name: i + 1 for i, name in enumerate(MASTER_COLUMNS)}
        ws.cell(row=2, column=col_idx["Review_Status"]).value = "APPROVED"
        wb.save(str(out_xlsx))

        buf_b1 = io.StringIO()
        with contextlib.redirect_stdout(buf_b1):
            res_b1 = generate_from_excel(excel_path=out_xlsx, run_dir=run_dir)
        out_b1 = buf_b1.getvalue()
        self.assertEqual(res_b1["generated_count"], 1)
        self.assertIn("FINAL LETTERS FOLDER (DOCX & PDF):", out_b1)
        self.assertIn("generated_letters", out_b1)


if __name__ == "__main__":
    unittest.main()
