"""
PETITION-automation — Two-Stage Excel-First Production Workflow
Stage A: Batch PDFs -> Master Review Excel (.xlsx) with Petitions_Master & Extraction_Audit sheets.
Stage B: Verified Master Review Excel -> 1-page Word (.docx) & PDF letters with QA-01..QA-10.
"""

import json
import logging
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from extractor.parser import INSURER_LOOKUP
from extractor.pipeline import ExtractionPipeline
from integration.field_mapper import format_letter_date
from production.hash_registry import HashRegistry
from template_filler.filler import MasterTemplateFiller
from utils.kruti_dev import unicode_to_kruti_dev
from utils.transliteration import transliterate_hindi_name
from validator.validator import PetitionValidator

logger = logging.getLogger(__name__)

DEFAULT_INPUT_PDF_DIR = Path("input_petitions")
DEFAULT_EXCEL_REVIEW_DIR = Path("output/excel_review")
DEFAULT_EXCEL_OUTPUT_PATH = DEFAULT_EXCEL_REVIEW_DIR / "Master_Review_Upgraded.xlsx"
DEFAULT_RUN_DIR = Path("output/runs/latest_letters")

PUT_PDFS_NOTE_TEXT = (
    "PETITION-AUTOMATION - DROP SCANNED PETITION PDFS HERE & COMMAND REFERENCE\n"
    "========================================================================\n\n"
    "THE 3 STANDARD FOLDERS\n"
    "----------------------\n"
    "  1. Input PDFs     : input_petitions\\\n"
    "     -> Drop your scanned Hindi MACT petition PDF files (*.pdf) here.\n"
    "     -> Files placed here are strictly READ-ONLY. They are never modified, moved, or deleted.\n\n"
    "  2. Verify Excel   : output\\excel_review\\Master_Review_Upgraded.xlsx\n"
    "     -> Review and approve extracted rows in this workbook after Stage A.\n\n"
    "  3. Final Letters  : output\\runs\\latest_letters\\generated_letters\\\n"
    "     -> Collect your final 1-page Word (.docx) and PDF (.pdf) letters here after Stage B.\n\n\n"
    "========================================================================\n"
    "1. ONE-CLICK WINDOWS LAUNCHERS (RECOMMENDED FOR DAILY USE)\n"
    "========================================================================\n"
    "  setup.bat\n"
    "    What it does: First-time setup. Checks Python, installs/updates dependencies\n"
    "    from requirements.txt, verifies Tesseract OCR + Hindi ('hin') pack and\n"
    "    Microsoft Word COM automation, creates standard folders, and runs a smoke test.\n\n"
    "  run_petition.bat\n"
    "    What it does: Opens the interactive daily launcher showing all 3 folders:\n"
    "      [1] Extract PDFs to Excel (Stage A)\n"
    "          -> Press Enter to read input_petitions\\ (or type samples), writes Excel,\n"
    "             and opens output\\excel_review\\ in File Explorer.\n"
    "      [2] Generate Letters from APPROVED Excel Rows (Stage B)\n"
    "          -> Processes ONLY rows where Review_Status == APPROVED, saves 1-page\n"
    "             DOCX & PDF letters to output\\runs\\latest_letters\\generated_letters\\,\n"
    "             and opens that folder in File Explorer.\n"
    "      [3] Generate Letters for APPROVED + READY Rows (Stage B)\n"
    "          -> Same as [2], plus processes rows marked READY automatically.\n"
    "      [4] Run Full Verification Tests\n"
    "          -> Runs all unit and integration tests (py -m unittest discover -v).\n"
    "      [5] Exit\n\n\n"
    "========================================================================\n"
    "2. STAGE A - EXTRACT PETITION PDFS TO EXCEL (CLI COMMANDS)\n"
    "========================================================================\n"
    "  python src/production/cli.py extract-to-excel\n"
    "    What it does: Default zero-flag Stage A run. Reads all *.pdf files from\n"
    "    input_petitions\\, runs 300 DPI OCR + parser, sets Letter_Date to today,\n"
    "    and writes output\\excel_review\\Master_Review_Upgraded.xlsx.\n\n"
    "  python src/production/cli.py extract-to-excel --folder samples\n"
    "    What it does: Extracts all *.pdf files from a specific folder (e.g. samples\\)\n"
    "    instead of input_petitions\\.\n\n"
    "  python src/production/cli.py extract-to-excel --files \"input_petitions\\case1.pdf\" \"input_petitions\\case2.pdf\"\n"
    "    What it does: Extracts only the listed PDF file(s) instead of an entire folder.\n\n"
    "  python src/production/cli.py extract-to-excel --output output/excel_review/My_Batch.xlsx\n"
    "    What it does: Saves the generated Excel workbook to a custom file path.\n\n"
    "  python src/production/cli.py extract-to-excel --folder samples --cache-dir output/excel_review/extracted_json\n"
    "    What it does: Fast rebuild of the Excel workbook from cached *_record.json\n"
    "    files without re-running slow Tesseract OCR.\n\n\n"
    "========================================================================\n"
    "3. EXCEL VERIFICATION CHECKLIST (BETWEEN STAGE A & STAGE B)\n"
    "========================================================================\n"
    "  1. Open: output\\excel_review\\Master_Review_Upgraded.xlsx\n"
    "  2. Check/edit any amber-highlighted cells (Insured_Name_Eng, Driver_Name_Eng,\n"
    "     Vehicle_Reg_No, Accident_Date, MACT_Case_No, Claim_No, etc.).\n"
    "  3. Set Generate_Insured_Letter / Generate_Driver_Letter to YES or NO.\n"
    "  4. Change Review_Status (Column C) to APPROVED for rows you want to print.\n"
    "  5. Save (Ctrl + S) and CLOSE Excel before running Stage B.\n\n\n"
    "========================================================================\n"
    "4. STAGE B - GENERATE 1-PAGE WORD & PDF LETTERS (CLI COMMANDS)\n"
    "========================================================================\n"
    "  python src/production/cli.py generate-from-excel\n"
    "    What it does: Default zero-flag Stage B run. Reads\n"
    "    output\\excel_review\\Master_Review_Upgraded.xlsx, processes ONLY APPROVED rows,\n"
    "    creates 1-page .docx and .pdf letters in output\\runs\\latest_letters\\generated_letters\\,\n"
    "    runs QA-01 to QA-10 checks, and writes generation_audit_log.json + *_with_log.xlsx.\n\n"
    "  python src/production/cli.py generate-from-excel --include-ready\n"
    "    What it does: Processes BOTH APPROVED and READY rows (skips NEEDS_REVIEW).\n\n"
    "  python src/production/cli.py generate-from-excel --excel output/excel_review/My_Batch.xlsx --run-dir output/runs/my_run\n"
    "    What it does: Uses a custom edited Excel workbook and saves generated letters\n"
    "    and audit logs into a custom run folder.\n\n\n"
    "========================================================================\n"
    "5. DIRECT / PILOT CLI COMMANDS (ADVANCED WORKFLOW)\n"
    "========================================================================\n"
    "  python src/production/cli.py --pilot --auto-review-blank\n"
    "    What it does: Runs the controlled 3-petition pilot batch directly without Excel,\n"
    "    leaving flagged review fields blank per R3-02.\n\n"
    "  python src/production/cli.py --files \"samples\\petition_copy_19.pdf\" --dry-run\n"
    "    What it does: Runs extraction and schema validation only without generating letters.\n\n"
    "  python src/production/cli.py --files \"samples\\petition_copy_19.pdf\" --interactive\n"
    "    What it does: Prompts interactively in the terminal to approve/correct each\n"
    "    flagged field before generating the letter.\n\n"
    "  Additional Direct/Pilot Flags:\n"
    "    --allow-duplicates   Re-process PDFs even if already in logs/file_hash_registry.json\n"
    "    --cache-dir <dir>    Reuse cached JSON extraction records\n\n\n"
    "========================================================================\n"
    "6. TESTING & SAFETY VERIFICATION COMMANDS\n"
    "========================================================================\n"
    "  py -m unittest discover\n"
    "    What it does: Runs the full unit and integration test suite (all tests must PASS).\n\n"
    "  py -m unittest discover -v\n"
    "    What it does: Runs the full test suite with detailed per-test pass/fail names.\n\n"
    "  powershell -Command \"Get-FileHash 'templates/master_template.doc','templates/134 C Letter - Insured Visit - Death Case.doc' -Algorithm SHA256\"\n"
    "    What it does: Verifies that both protected read-only master .doc templates\n"
    "    are completely untouched (matches baseline SHA-256 checksums).\n"
)


def ensure_user_folders(base_dir: Optional[Path] = None) -> Dict[str, Path]:
    """Ensures standard input_petitions, output/excel_review, and output/runs/latest_letters/generated_letters folders exist."""
    root = Path(base_dir) if base_dir else Path(".")
    input_dir = root / DEFAULT_INPUT_PDF_DIR
    excel_dir = root / DEFAULT_EXCEL_REVIEW_DIR
    letters_dir = root / DEFAULT_RUN_DIR / "generated_letters"

    input_dir.mkdir(parents=True, exist_ok=True)
    excel_dir.mkdir(parents=True, exist_ok=True)
    letters_dir.mkdir(parents=True, exist_ok=True)

    note_path = input_dir / "PUT_PETITION_PDFS_HERE.txt"
    if not note_path.exists():
        note_path.write_text(PUT_PDFS_NOTE_TEXT, encoding="utf-8")

    return {
        "input_dir": input_dir,
        "excel_dir": excel_dir,
        "letters_dir": letters_dir,
        "readme_note": note_path,
    }


def format_stage_a_guidance(input_source: Path, excel_path: Path, total_pdfs: int) -> str:
    """Formats a clear boxed next-step terminal guide after Stage A finishes."""
    resolved_in = Path(input_source).resolve()
    resolved_xlsx = Path(excel_path).resolve()
    is_default_xlsx = (
        excel_path.as_posix().rstrip("/") == DEFAULT_EXCEL_OUTPUT_PATH.as_posix()
        or excel_path.resolve() == DEFAULT_EXCEL_OUTPUT_PATH.resolve()
    )
    next_cmd = (
        "python src/production/cli.py generate-from-excel"
        if is_default_xlsx
        else f'python src/production/cli.py generate-from-excel --excel "{excel_path}"'
    )
    lines = [
        "",
        "========================================================================",
        f"  STAGE A COMPLETE - EXTRACTED {total_pdfs} PETITION PDF(S) TO EXCEL",
        "========================================================================",
        f"  STEP 1 (INPUT PDFs):       {resolved_in}",
        f"  STEP 2 (VERIFY IN EXCEL):  {resolved_xlsx}",
        "",
        "  What to do next in Excel:",
        "    1. Open the Excel file above.",
        "    2. Check/edit any amber-highlighted cells (Insured_Name_Eng,",
        "       Driver_Name_Eng, Vehicle_Reg_No, Accident_Date, MACT_Case_No, Claim_No).",
        "    3. Change Review_Status (Column C) to APPROVED for rows to print.",
        "    4. Save (Ctrl + S) and CLOSE Excel.",
        "",
        "  STEP 3 (GENERATE LETTERS): Run Stage B next:",
        f"    {next_cmd}",
        "========================================================================",
        "",
    ]
    return "\n".join(lines)


def format_stage_b_guidance(
    excel_path: Path,
    run_dir: Path,
    generated_count: int,
    skipped_count: int,
    audit_json: Path,
    excel_with_log: Path,
) -> str:
    """Formats a clear boxed summary or zero-approved reminder after Stage B finishes."""
    resolved_xlsx = Path(excel_path).resolve()
    resolved_letters = (Path(run_dir) / "generated_letters").resolve()
    resolved_audit = Path(audit_json).resolve()
    resolved_log_xlsx = Path(excel_with_log).resolve()

    if generated_count == 0:
        lines = [
            "",
            "========================================================================",
            "  STAGE B NOTICE - 0 LETTERS GENERATED (NO ROWS MARKED 'APPROVED')",
            "========================================================================",
            f"  EXCEL FILE CHECKED: {resolved_xlsx}",
            f"  ROWS SKIPPED:       {skipped_count}",
            "",
            "  How to generate letters:",
            "    1. Open the Excel file above.",
            "    2. Change Review_Status (Column C) to APPROVED on the desired rows.",
            "    3. Save (Ctrl + S) and CLOSE Excel.",
            "    4. Re-run: python src/production/cli.py generate-from-excel",
            "       (Or pass --include-ready to generate READY rows immediately.)",
            "========================================================================",
            "",
        ]
    else:
        lines = [
            "",
            "========================================================================",
            f"  STAGE B COMPLETE - GENERATED {generated_count} LETTER(S) (SKIPPED: {skipped_count})",
            "========================================================================",
            f"  FINAL LETTERS FOLDER (DOCX & PDF): {resolved_letters}",
            f"  AUDIT LOG (JSON):                  {resolved_audit}",
            f"  EXCEL WITH GENERATION LOG:         {resolved_log_xlsx}",
            "========================================================================",
            "",
        ]
    return "\n".join(lines)

MASTER_COLUMNS = [
    "Doc_ID",
    "Source_PDF_Filename",
    "Review_Status",
    "Review_Notes",
    "Generate_Insured_Letter",
    "Insured_Name_Eng",
    "Insured_Address_Line1_Eng",
    "Insured_Address_Line2_Eng",
    "Generate_Driver_Letter",
    "Driver_Name_Eng",
    "Driver_Address_Line1_Eng",
    "Driver_Address_Line2_Eng",
    "Letter_Date",
    "MACT_Case_No",
    "Vehicle_Reg_No",
    "Accident_Date",
    "Claim_No",
    "Court_Location",
    "Insurer_Name_Hindi",
    "Insurer_CC_Line_Eng",
    "Injured_Person_Name_Hindi",
    "Claimant_Name_Hindi",
    "Case_Type",
    "Police_Station",
    "FIR_Crime_No",
    "Policy_No",
    "Claim_Amount_INR",
    "Source_SHA256",
]

AUDIT_COLUMNS = [
    "Doc_ID",
    "Source_PDF_Filename",
    "Field_Name",
    "Extracted_Value",
    "Confidence",
    "Review_Flag",
    "Source_Page",
    "Raw_Candidates_Or_Notes",
    "Evidence_Snippet",
]

INSURER_CANONICAL_TO_HINDI = {
    "Cholamandalam M S General Insurance Ltd.": "चोलमण्डलम् एम एस जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "H.D.F.C. ERGO General Insurance Ltd.": "एचडीएफसी एर्गो जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "TATA AIG General Insurance Co. Ltd.": "टाटा एआईजी जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "ICICI Lombard General Insurance Co. Ltd.": "आईसीआईसीआई लम्बार्ड जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "Bajaj Allianz General Insurance Co. Ltd.": "बजाज आलियांज जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "SBI General Insurance Co. Ltd.": "एसबीआई जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "Reliance General Insurance Co. Ltd.": "रिलायंस जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "The New India Assurance Co. Ltd.": "द न्यू इंडिया एश्योरेंस कम्पनी लिमिटेड",
    "National Insurance Co. Ltd.": "नेशनल इंश्योरेंस कम्पनी लिमिटेड",
    "The Oriental Insurance Co. Ltd.": "द ओरिएंटल इंश्योरेंस कम्पनी लिमिटेड",
    "United India Insurance Co. Ltd.": "यूनाइटेड इंडिया इंश्योरेंस कम्पनी लिमिटेड",
    "Go Digit General Insurance Ltd.": "गो डिजिट जनरल इंश्योरेंस लिमिटेड",
    "Zurich Kotak General Insurance Co. Ltd.": "ज़्यूरिख कोटक जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "Shriram General Insurance Co. Ltd.": "श्रीराम जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "IFFCO Tokio General Insurance Co. Ltd.": "इफ्को टोकियो जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "Future Generali India Insurance Co. Ltd.": "फ्यूचर जनराली इंडिया इंश्योरेंस कम्पनी लिमिटेड",
    "Royal Sundaram General Insurance Co. Ltd.": "रॉयल सुन्दरम जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "Magma HDI General Insurance Co. Ltd.": "मैग्मा एचडीआई जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "Liberty General Insurance Ltd.": "लिबर्टी जनरल इंश्योरेंस लिमिटेड",
    "Universal Sompo General Insurance Co. Ltd.": "यूनिवर्सल सोम्पो जनरल इंश्योरेंस कम्पनी लिमिटेड",
    "Acko General Insurance Ltd.": "एको जनरल इंश्योरेंस लिमिटेड",
    "Navi General Insurance Ltd.": "नवी जनरल इंश्योरेंस लिमिटेड",
    "Raheja QBE General Insurance Co. Ltd.": "रहेजा क्यूबीई जनरल इंश्योरेंस कम्पनी लिमिटेड",
}


def _clean_eng_address(addr: Optional[str]) -> str:
    if not addr:
        return ""
    addr_str = str(addr).strip()
    if re.search(r"[\u0900-\u097F]", addr_str):
        return transliterate_hindi_name(addr_str)
    return addr_str


def _resolve_insurer_hindi(insurer: Optional[Dict[str, Any]]) -> str:
    if not insurer:
        return ""
    ne = (insurer.get("name_english") or "").strip()
    if ne in INSURER_CANONICAL_TO_HINDI:
        return INSURER_CANONICAL_TO_HINDI[ne]
    nh = (insurer.get("name_hindi") or "").strip()
    if nh and re.search(r"[\u0900-\u097F]", nh):
        return nh
    return nh or ne


def _insurer_hindi_to_kruti(insurer_hindi: str) -> str:
    """Converts Unicode Hindi insurer name to Kruti Dev 010, using verified lookup when canonical."""
    val = (insurer_hindi or "").strip()
    if not val:
        return ""
    for item in INSURER_LOOKUP:
        canonical_hi = INSURER_CANONICAL_TO_HINDI.get(item["canonical_name"], "")
        if val == canonical_hi or val == item["canonical_name"]:
            return item["kruti_dev_name"]
    if re.search(r"[\u0900-\u097F]", val):
        return unicode_to_kruti_dev(val)
    return val


def _resolve_working_master_docx(working_master_docx: Optional[Path] = None) -> Path:
    candidates = [
        working_master_docx,
        Path("output/test_phase2/bangars_death_template.docx"),
        Path("output/test_phase2/master_template_inspect.docx"),
        Path("templates/master_template 1.docx"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    raise FileNotFoundError("No working master DOCX template found.")


def _cell_str(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if s.lower() in {"none", "null", "n/a", "nan"}:
        return ""
    return s


def _build_review_notes(record: Dict[str, Any]) -> str:
    notes: List[str] = []
    case = record.get("case", {})
    veh = record.get("vehicle", {})
    acc = record.get("accident", {})
    ext = record.get("extraction_report", {})
    parties = {p.get("role"): p for p in record.get("parties", []) if p.get("role")}

    owner = parties.get("vehicle_owner")
    driver = parties.get("driver")
    insurer = parties.get("insurance_company")
    claimant = parties.get("claimant")

    if ext.get("has_co_claimants"):
        cnt = ext.get("claimant_count", 2)
        notes.append(f"Multi-claimant ({cnt} entries; Primary #1 extracted + व अन्य)")
    if ext.get("combined_driver_owner"):
        notes.append("Combined Driver & Owner (same individual)")
    if ext.get("cover_letter", {}).get("detected"):
        cl = ext["cover_letter"]
        notes.append(f"Cover letter p.{cl.get('page_num')} corroborated ({cl.get('case_title', '')})")

    if not owner or not owner.get("name_english") or owner.get("review_flag"):
        pg = owner.get("source_page") if owner else "N/A"
        notes.append(f"Missing/flagged Insured (p.{pg})")
    if driver and driver.get("review_flag"):
        notes.append(f"Missing/flagged Driver (p.{driver.get('source_page', 'N/A')})")
    if veh.get("review_flag") or not veh.get("registration_number"):
        cands = veh.get("raw_candidates", [])
        cand_txt = f" candidates={cands}" if cands else ""
        notes.append(f"Missing/ambiguous Vehicle Reg (p.{veh.get('source_page', 'N/A')}){cand_txt}")
    if not acc.get("date"):
        notes.append("Missing Accident Date")
    if not case.get("case_number"):
        notes.append("MACT Case No. blank on filing")
    if not case.get("claim_number"):
        notes.append("Claim_No absent (optional)")
    if not insurer or not insurer.get("cc_line"):
        notes.append(f"Missing Insurer CC (p.{insurer.get('source_page', 'N/A') if insurer else 'N/A'})")
    elif insurer.get("review_flag"):
        notes.append(f"Insurer branch ambiguity ({insurer.get('branch')}); primary branch pre-filled")
    if not claimant or not claimant.get("name_hindi"):
        notes.append("Missing Claimant Hindi Name")

    return "; ".join(notes) if notes else "All core fields extracted cleanly."


def _determine_case_type(record: Dict[str, Any]) -> str:
    parties = {p.get("role"): p for p in record.get("parties", []) if p.get("role")}
    injured = parties.get("injured_person") or {}
    if injured.get("injury_type") == "death":
        return "Death"
    ev = str(injured.get("source_evidence") or "")
    if re.search(r"मृतक|मृत्यु", ev):
        return "Death"
    return "Injury"


def extract_to_excel(
    pdf_paths: List[Path],
    output_excel_path: Path,
    cache_dir: Optional[Path] = None,
    extracted_json_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    STAGE A: Batch PDFs -> Master Review Excel (.xlsx).
    Never modifies, moves, or deletes original PDFs.
    """
    output_excel_path = Path(output_excel_path)
    output_excel_path.parent.mkdir(parents=True, exist_ok=True)
    json_dir = Path(extracted_json_dir) if extracted_json_dir else (output_excel_path.parent / "extracted_json")
    json_dir.mkdir(parents=True, exist_ok=True)

    pipeline = ExtractionPipeline(output_dir=json_dir)

    wb = Workbook()
    ws_master = wb.active
    ws_master.title = "Petitions_Master"
    ws_audit = wb.create_sheet(title="Extraction_Audit")

    ws_master.append(MASTER_COLUMNS)
    ws_audit.append(AUDIT_COLUMNS)

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    review_fill = PatternFill(start_color="FFF3CD", end_color="FFF3CD", fill_type="solid")
    wrap_align = Alignment(wrap_text=True, vertical="top")

    for ws in (ws_master, ws_audit):
        ws.freeze_panes = "A2"
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(wrap_text=True, vertical="center")

    preview_rows: List[Dict[str, Any]] = []
    highlight_fields = {
        "Insured_Name_Eng",
        "Insured_Address_Line1_Eng",
        "Insured_Address_Line2_Eng",
        "MACT_Case_No",
        "Vehicle_Reg_No",
        "Accident_Date",
        "Claim_No",
        "Court_Location",
        "Insurer_Name_Hindi",
        "Insurer_CC_Line_Eng",
        "Injured_Person_Name_Hindi",
        "Claimant_Name_Hindi",
    }

    for pdf_path in pdf_paths:
        pdf_path = Path(pdf_path)
        sha256 = HashRegistry.calculate_sha256(pdf_path)
        doc_id = f"DOC_{sha256[:8]}"

        record = None
        if cache_dir:
            cached_file = Path(cache_dir) / f"{pdf_path.stem}_record.json"
            if cached_file.exists():
                with open(cached_file, "r", encoding="utf-8") as f:
                    record = json.load(f)
        if record is None:
            record = pipeline.process_pdf(pdf_path)

        case = record.get("case", {})
        veh = record.get("vehicle", {})
        acc = record.get("accident", {})
        ext = record.get("extraction_report", {})
        parties = {p.get("role"): p for p in record.get("parties", []) if p.get("role")}

        claimant = parties.get("claimant") or {}
        injured = parties.get("injured_person") or {}
        owner = parties.get("vehicle_owner") or {}
        driver = parties.get("driver") or {}
        insurer = parties.get("insurance_company") or {}

        owner_name_raw = (owner.get("name_english") or "").strip()
        driver_name_raw = (driver.get("name_english") or "").strip()
        # Allow pre-fill if name_english is valid (not just a relation prefix like 'S/o ...'), even if Latin noise set review_flag
        owner_ok = bool(owner_name_raw) and not re.match(r"^(?:S/o|W/o|D/o)\b", owner_name_raw) and (
            not owner.get("review_flag") or bool(owner.get("had_latin_noise"))
        )
        driver_ok = bool(driver_name_raw) and not re.match(r"^(?:S/o|W/o|D/o)\b", driver_name_raw) and (
            not driver.get("review_flag") or bool(driver.get("had_latin_noise"))
        )

        insured_name = owner_name_raw if owner_ok else ""
        insured_addr1 = _clean_eng_address(owner.get("address_line1")) if owner_ok else ""
        insured_addr2 = _clean_eng_address(owner.get("address_line2")) if owner_ok else ""

        driver_name = driver_name_raw if driver_ok else ""
        driver_addr1 = _clean_eng_address(driver.get("address_line1")) if driver_ok else ""
        driver_addr2 = _clean_eng_address(driver.get("address_line2")) if driver_ok else ""

        if insured_name and not insured_addr2 and case.get("court_location"):
            court_dist = case["court_location"].split("(")[0].strip()
            if court_dist:
                insured_addr2 = f"District - {court_dist} (M.P.)"
        if driver_name and not driver_addr2 and case.get("court_location"):
            court_dist = case["court_location"].split("(")[0].strip()
            if court_dist:
                driver_addr2 = f"District - {court_dist} (M.P.)"

        veh_reg = "" if veh.get("review_flag") else (veh.get("registration_number") or "").strip()
        if insurer.get("review_flag") and insurer.get("primary_branch") and insurer.get("name_english"):
            raw_cc = f"CC: 1. {insurer['name_english'].rstrip('.')}, {insurer['primary_branch']} branch."
        elif insurer.get("review_flag"):
            raw_cc = ""
        else:
            raw_cc = (insurer.get("cc_line") or "").strip()
        cc_line = re.sub(r"\.{2,}$", ".", raw_cc) if raw_cc else ""
        insurer_hi = _resolve_insurer_hindi(insurer)
        injured_hi = (injured.get("name_hindi") or "").strip()
        claimant_hi = (claimant.get("name_hindi") or "").strip()
        acc_date = (acc.get("date") or "").strip()
        mact_no = (case.get("case_number") or "").strip()
        claim_no = (case.get("claim_number") or "").strip()
        court_loc = (case.get("court_location") or "").strip()
        letter_dt = datetime.now().strftime("%d-%b-%Y")

        has_ocr_conflict = (
            bool(veh.get("review_flag"))
            or bool(insurer.get("review_flag"))
            or bool(owner.get("review_flag"))
            or float(ext.get("overall_confidence", 1.0)) < 0.80
        )
        needs_review = (
            has_ocr_conflict
            or not (insured_name or driver_name)
            or not veh_reg
            or not acc_date
            or not court_loc
            or not insurer_hi
            or not cc_line
            or not claimant_hi
        )
        review_status = "NEEDS_REVIEW" if needs_review else "READY"
        review_notes = _build_review_notes(record)

        row_dict = {
            "Doc_ID": doc_id,
            "Source_PDF_Filename": pdf_path.name,
            "Review_Status": review_status,
            "Review_Notes": review_notes,
            "Generate_Insured_Letter": "YES" if insured_name else "NO",
            "Insured_Name_Eng": insured_name,
            "Insured_Address_Line1_Eng": insured_addr1,
            "Insured_Address_Line2_Eng": insured_addr2,
            "Generate_Driver_Letter": "YES" if driver_name else "NO",
            "Driver_Name_Eng": driver_name,
            "Driver_Address_Line1_Eng": driver_addr1,
            "Driver_Address_Line2_Eng": driver_addr2,
            "Letter_Date": letter_dt,
            "MACT_Case_No": mact_no,
            "Vehicle_Reg_No": veh_reg,
            "Accident_Date": acc_date,
            "Claim_No": claim_no,
            "Court_Location": court_loc,
            "Insurer_Name_Hindi": insurer_hi,
            "Insurer_CC_Line_Eng": cc_line,
            "Injured_Person_Name_Hindi": injured_hi,
            "Claimant_Name_Hindi": claimant_hi,
            "Case_Type": _determine_case_type(record),
            "Police_Station": (acc.get("police_station") or "").strip(),
            "FIR_Crime_No": (acc.get("crime_number") or "").strip(),
            "Policy_No": (insurer.get("policy_number") or "").strip(),
            "Claim_Amount_INR": (case.get("claim_amount_inr") or "").strip(),
            "Source_SHA256": sha256,
        }
        preview_rows.append(row_dict)

        ws_master.append([row_dict[col] for col in MASTER_COLUMNS])
        row_idx = ws_master.max_row
        for col_idx, col_name in enumerate(MASTER_COLUMNS, 1):
            cell = ws_master.cell(row=row_idx, column=col_idx)
            cell.alignment = wrap_align
            if col_name == "Review_Status" and review_status == "NEEDS_REVIEW":
                cell.fill = review_fill
            elif col_name == "Insurer_CC_Line_Eng" and insurer.get("review_flag"):
                cell.fill = review_fill
            elif col_name in highlight_fields and not str(cell.value or "").strip():
                cell.fill = review_fill

        # Populate Extraction_Audit rows
        audit_entries = [
            ("case.case_number", case.get("case_number"), case.get("confidence"), not bool(case.get("case_number")), case.get("source_page"), "", case.get("source_evidence")),
            ("case.court_location", case.get("court_location"), case.get("confidence"), not bool(case.get("court_location")), case.get("source_page"), "", case.get("source_evidence")),
            ("vehicle.registration_number", veh.get("registration_number"), veh.get("confidence"), bool(veh.get("review_flag")), veh.get("source_page"), str(veh.get("raw_candidates") or veh.get("notes") or ""), veh.get("source_evidence")),
            ("accident.date", acc.get("date"), acc.get("confidence"), not bool(acc.get("date")), acc.get("source_page"), "", acc.get("source_evidence")),
        ]
        for role_key in ["claimant", "injured_person", "vehicle_owner", "driver", "insurance_company"]:
            p = parties.get(role_key)
            if p:
                val = p.get("name_hindi") or p.get("name_english") or p.get("cc_line")
                extra = p.get("notes") or (f"co_claimants={p.get('claimant_count')}" if p.get("has_co_claimants") else "")
                audit_entries.append((
                    f"parties.{role_key}",
                    val,
                    p.get("confidence"),
                    bool(p.get("review_flag")),
                    p.get("source_page"),
                    extra,
                    p.get("source_evidence"),
                ))
        if ext.get("cover_letter"):
            cl = ext["cover_letter"]
            audit_entries.append((
                "cover_letter",
                cl.get("case_title"),
                0.85,
                False,
                cl.get("page_num"),
                f"case={cl.get('case_number')}, veh={cl.get('vehicle_reg')}, court={cl.get('court_location')}",
                cl.get("source_evidence"),
            ))

        for fname, fval, fconf, fflag, fpage, fcands, fev in audit_entries:
            ws_audit.append([
                doc_id,
                pdf_path.name,
                fname,
                _cell_str(fval),
                fconf if fconf is not None else "",
                "YES" if fflag else "NO",
                fpage if fpage is not None else "",
                _cell_str(fcands),
                _cell_str(fev),
            ])
            a_row = ws_audit.max_row
            for c_i in range(1, len(AUDIT_COLUMNS) + 1):
                c_obj = ws_audit.cell(row=a_row, column=c_i)
                c_obj.alignment = wrap_align
                if fflag:
                    c_obj.fill = review_fill

    # Auto-fit readable column widths
    for ws in (ws_master, ws_audit):
        for col_cells in ws.columns:
            col_letter = get_column_letter(col_cells[0].column)
            max_len = 0
            for c in col_cells:
                val_str = str(c.value or "")
                first_line = val_str.split("\n")[0]
                if len(first_line) > max_len:
                    max_len = len(first_line)
            ws.column_dimensions[col_letter].width = max(14, min(46, max_len + 4))

    wb.save(str(output_excel_path))
    if output_excel_path.name == "Master_Review.xlsx":
        shutil.copy2(output_excel_path, output_excel_path.parent / "Master_Review_Filled.xlsx")
    input_source = pdf_paths[0].parent if pdf_paths else DEFAULT_INPUT_PDF_DIR
    guidance_banner = format_stage_a_guidance(input_source, output_excel_path, len(pdf_paths))
    print(guidance_banner)
    return {
        "excel_path": str(output_excel_path),
        "total_pdfs": len(pdf_paths),
        "rows": preview_rows,
        "guidance_banner": guidance_banner,
    }


def _render_and_count_pages_com(docx_path: Path, pdf_path: Path) -> Tuple[Optional[int], bool]:
    ps_script = Path(__file__).resolve().parent.parent / "utils" / "get_page_count.ps1"
    if not ps_script.exists():
        return None, False
    cmd = [
        "powershell",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(ps_script),
        "-docxPath",
        str(docx_path.resolve()),
        "-pdfPath",
        str(pdf_path.resolve()),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        page_count = None
        for line in res.stdout.splitlines():
            if "Page Count:" in line:
                try:
                    page_count = int(line.split(":")[-1].strip())
                except ValueError:
                    pass
        return page_count, pdf_path.exists()
    except Exception as e:
        logger.error(f"Word COM error: {e}")
        return None, False


def generate_from_excel(
    excel_path: Path,
    run_dir: Path,
    include_ready: bool = False,
    master_doc_path: Path = Path("templates/master_template.doc"),
    working_master_docx: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    STAGE B: Verified Master Review Excel -> Word (.docx) & PDF letters.
    Treats Petitions_Master in excel_path as the SINGLE SOURCE OF TRUTH.
    """
    excel_path = Path(excel_path)
    run_dir = Path(run_dir)
    letters_dir = run_dir / "generated_letters"
    audit_dir = run_dir / "audit_logs"
    letters_dir.mkdir(parents=True, exist_ok=True)
    audit_dir.mkdir(parents=True, exist_ok=True)

    # Verify baseline master_template.doc SHA-256 BEFORE generation
    pre_hash = PetitionValidator.validate_master_template_hash(master_doc_path)
    if not pre_hash.passed:
        raise RuntimeError(f"Master template hash check failed BEFORE generation: {pre_hash.issues}")

    master_docx = _resolve_working_master_docx(working_master_docx)
    filler = MasterTemplateFiller(master_docx)

    wb = load_workbook(str(excel_path), data_only=True)
    if "Petitions_Master" not in wb.sheetnames:
        raise ValueError("Excel workbook missing required 'Petitions_Master' sheet.")
    ws = wb["Petitions_Master"]

    headers = [_cell_str(c.value) for c in ws[1]]
    allowed_statuses = {"APPROVED", "READY"} if include_ready else {"APPROVED"}

    generated_letters: List[Dict[str, Any]] = []
    skipped_rows: List[Dict[str, Any]] = []

    for row_num in range(2, ws.max_row + 1):
        row_vals = [ws.cell(row=row_num, column=c_i).value for c_i in range(1, len(headers) + 1)]
        if not any(v is not None and str(v).strip() != "" for v in row_vals):
            continue
        row = {headers[i]: _cell_str(row_vals[i]) for i in range(len(headers))}

        doc_id = row.get("Doc_ID") or f"ROW_{row_num}"
        status = row.get("Review_Status", "").upper()
        if status not in allowed_statuses:
            skipped_rows.append({"Doc_ID": doc_id, "Review_Status": status, "Reason": "Status not approved"})
            continue

        # Build shared case/vehicle/accident/insurer/injured template fields
        insurer_kruti = _insurer_hindi_to_kruti(row.get("Insurer_Name_Hindi", ""))
        injured_hi = row.get("Injured_Person_Name_Hindi", "")
        claimant_hi = row.get("Claimant_Name_Hindi", "")
        # Body Paragraph 1 uses Injured_Person_Name_Hindi; Paragraph 2 uses Claimant_Name_Hindi
        body_name_hi = injured_hi or claimant_hi
        injured_kruti = unicode_to_kruti_dev(body_name_hi) if body_name_hi else ""
        claimant_kruti = unicode_to_kruti_dev(claimant_hi or body_name_hi) if (claimant_hi or body_name_hi) else ""
        case_type = row.get("Case_Type", "Injury") or "Injury"

        base_data = {
            "letter_date": (row.get("Letter_Date") or "").strip() or datetime.now().strftime("%d-%b-%Y"),
            "case_number": row.get("MACT_Case_No", ""),
            "vehicle_registration_number": row.get("Vehicle_Reg_No", ""),
            "accident_date": row.get("Accident_Date", ""),
            "claim_number": row.get("Claim_No", ""),
            "court_location": row.get("Court_Location", ""),
            "insurance_company_name_kruti": insurer_kruti,
            "injured_person_name_kruti": injured_kruti,
            "claimant_name_kruti": claimant_kruti,
            "case_type": case_type,
            "insurance_company_cc_line": row.get("Insurer_CC_Line_Eng", ""),
        }

        targets: List[Tuple[str, str, str, str, str]] = []
        if row.get("Generate_Insured_Letter", "").upper() == "YES":
            targets.append((
                "insured",
                row.get("Insured_Name_Eng", ""),
                "(Insured)" if row.get("Insured_Name_Eng", "") else "",
                row.get("Insured_Address_Line1_Eng", ""),
                row.get("Insured_Address_Line2_Eng", ""),
            ))
        if row.get("Generate_Driver_Letter", "").upper() == "YES":
            targets.append((
                "driver",
                row.get("Driver_Name_Eng", ""),
                "(Driver)" if row.get("Driver_Name_Eng", "") else "",
                row.get("Driver_Address_Line1_Eng", ""),
                row.get("Driver_Address_Line2_Eng", ""),
            ))

        if not targets:
            skipped_rows.append({"Doc_ID": doc_id, "Review_Status": status, "Reason": "Both Generate_Insured_Letter and Generate_Driver_Letter are NO"})
            continue

        for role_tag, r_name, r_label, r_addr1, r_addr2 in targets:
            t_data = dict(base_data)
            t_data["recipient_name"] = r_name
            t_data["recipient_role_label"] = r_label
            t_data["recipient_address_line1"] = r_addr1
            t_data["recipient_address_line2"] = r_addr2

            stem = f"{doc_id}_{role_tag}_letter"
            docx_path = letters_dir / f"{stem}.docx"
            pdf_path = letters_dir / f"{stem}.pdf"

            filler.fill_letter(t_data, docx_path)
            word_pages, export_ok = _render_and_count_pages_com(docx_path, pdf_path)

            pdf_pages = None
            if export_ok and pdf_path.exists():
                pdf_doc = fitz.open(str(pdf_path))
                pdf_pages = len(pdf_doc)

            qa_res = PetitionValidator.validate_output_letter(
                docx_path=docx_path,
                pdf_path=pdf_path if export_ok else None,
                master_template_path=master_doc_path,
            )

            generated_letters.append({
                "Doc_ID": doc_id,
                "Source_PDF_Filename": row.get("Source_PDF_Filename", ""),
                "Letter_Role": role_tag,
                "Recipient_Name": r_name,
                "DOCX_Path": str(docx_path),
                "PDF_Path": str(pdf_path) if export_ok else "",
                "Word_Page_Count": word_pages,
                "PDF_Page_Count": pdf_pages,
                "QA_Passed": qa_res.passed,
                "QA_Issues": [i.message for i in qa_res.issues],
                "Timestamp": datetime.now().isoformat(),
            })

    # Verify baseline master_template.doc SHA-256 AFTER generation
    post_hash = PetitionValidator.validate_master_template_hash(master_doc_path)
    if not post_hash.passed:
        raise RuntimeError(f"Master template hash check failed AFTER generation: {post_hash.issues}")

    summary = {
        "excel_source": str(excel_path),
        "run_dir": str(run_dir),
        "generated_count": len(generated_letters),
        "skipped_count": len(skipped_rows),
        "master_template_sha256_verified": post_hash.metadata.get("calculated_sha256"),
        "generated_letters": generated_letters,
        "skipped_rows": skipped_rows,
    }

    audit_json = audit_dir / "generation_audit_log.json"
    with open(audit_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # Write a copy of the Excel with a Generation_Log sheet (never mutating user's input Excel)
    excel_copy_path = audit_dir / f"{excel_path.stem}_with_log.xlsx"
    shutil.copy2(excel_path, excel_copy_path)
    wb_out = load_workbook(str(excel_copy_path))
    if "Generation_Log" in wb_out.sheetnames:
        del wb_out["Generation_Log"]
    ws_log = wb_out.create_sheet("Generation_Log")
    log_cols = ["Doc_ID", "Source_PDF_Filename", "Letter_Role", "Recipient_Name", "DOCX_Path", "PDF_Path", "Word_Page_Count", "PDF_Page_Count", "QA_Passed", "QA_Issues", "Timestamp"]
    ws_log.append(log_cols)
    for item in generated_letters:
        ws_log.append([
            item["Doc_ID"],
            item["Source_PDF_Filename"],
            item["Letter_Role"],
            item["Recipient_Name"],
            item["DOCX_Path"],
            item["PDF_Path"],
            item["Word_Page_Count"],
            item["PDF_Page_Count"],
            "PASS" if item["QA_Passed"] else "FAIL",
            "; ".join(item["QA_Issues"]),
            item["Timestamp"],
        ])
    wb_out.save(str(excel_copy_path))
    guidance_banner = format_stage_b_guidance(
        excel_path=excel_path,
        run_dir=run_dir,
        generated_count=len(generated_letters),
        skipped_count=len(skipped_rows),
        audit_json=audit_json,
        excel_with_log=excel_copy_path,
    )
    print(guidance_banner)
    summary["excel_with_log"] = str(excel_copy_path)
    summary["audit_json"] = str(audit_json)
    summary["guidance_banner"] = guidance_banner
    return summary
