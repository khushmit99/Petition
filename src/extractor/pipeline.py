"""
Petition Extraction Pipeline
Orchestrates PDF ingestion, OCR, parsing, transliteration, and report generation.
Produces validated PetitionRecord JSON and human-readable Markdown diagnostic reports.
"""

import json
import re
from pathlib import Path
from typing import Dict, Any, List

from extractor.pdf_loader import PDFLoader
from extractor.ocr_engine import OCREngine
from extractor.parser import PetitionParser


class ExtractionPipeline:
    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.loader = PDFLoader(dpi=300)
        self.ocr = OCREngine(languages="hin+eng")
        self.parser = PetitionParser()

    def process_pdf(self, pdf_path: Path) -> Dict[str, Any]:
        """
        Processes a single petition PDF through the complete extraction pipeline.
        """
        pdf_path = Path(pdf_path)
        print(f"Ingesting PDF: {pdf_path.name}...")
        loaded = self.loader.load_pdf(pdf_path)

        pages_text = []
        full_embedded_text = "\n".join(p["embedded_text"] for p in loaded["pages"])
        for page_data in loaded["pages"]:
            p_num = page_data["page_num"]
            print(f"  Running high-res OCR on page {p_num}/{loaded['page_count']}...")
            ocr_text = self.ocr.extract_text(page_data["image"])
            pages_text.append((p_num, ocr_text))

        print(f"Parsing structured fields for {pdf_path.name}...")
        record = self.parser.parse(pages_text, source_file=pdf_path.name, embedded_text=full_embedded_text)

        # If any party name had Latin OCR corruption (e.g. 'ee SHIR', 'SHR'), re-OCR party pages in pure 'hin' mode
        has_latin_noise = any(
            p.get("had_latin_noise") or (p.get("name_hindi") and re.search(r"[A-Za-z]{2,}", p["name_hindi"]))
            for p in record.get("parties", [])
            if p.get("role") in {"claimant", "injured_person", "vehicle_owner", "driver"}
        )
        if has_latin_noise:
            hin_pages = []
            for idx, page_data in enumerate(loaded["pages"]):
                p_num = page_data["page_num"]
                if idx < 3 or any(p.get("source_page") == p_num for p in record.get("parties", [])):
                    hin_txt = self.ocr.extract_text_hin(page_data["image"])
                    hin_pages.append((p_num, hin_txt))
                else:
                    hin_pages.append(pages_text[idx])
            hin_record = self.parser.parse(hin_pages, source_file=pdf_path.name, embedded_text=full_embedded_text)
            # Merge cleaner Hindi names from hin_record when they eliminate Latin noise
            orig_parties = {p["role"]: p for p in record.get("parties", []) if p.get("role")}
            for hp in hin_record.get("parties", []):
                role = hp.get("role")
                if role in {"claimant", "injured_person", "vehicle_owner", "driver"} and hp.get("name_hindi"):
                    op = orig_parties.get(role)
                    if not op or op.get("had_latin_noise") or not op.get("name_hindi"):
                        if not hp.get("had_latin_noise"):
                            # Replace with clean hin-OCR party
                            record["parties"] = [p for p in record["parties"] if p.get("role") != role] + [hp]

            # Re-sync injured_person.is_same_as_claimant against final merged claimant
            final_claimant = next((p for p in record.get("parties", []) if p.get("role") == "claimant"), None)
            final_injured = next((p for p in record.get("parties", []) if p.get("role") == "injured_person"), None)
            if final_claimant and final_injured and final_claimant.get("name_hindi") and final_injured.get("name_hindi"):
                clm_tok = final_claimant["name_hindi"].split()[0]
                clm_pre = clm_tok[:2] if len(clm_tok) >= 2 else clm_tok
                if final_injured.get("injury_type") != "death" and (
                    clm_tok in final_injured["name_hindi"] or (clm_pre and clm_pre in final_injured["name_hindi"])
                ):
                    final_injured["is_same_as_claimant"] = True

        # Write JSON output
        out_json_path = self.output_dir / f"{pdf_path.stem}_record.json"
        with open(out_json_path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)

        # Write Human-Readable Report
        out_report_path = self.output_dir / f"{pdf_path.stem}_report.md"
        self._write_markdown_report(record, out_report_path)

        print(f"Finished {pdf_path.name}. Output: {out_json_path}")
        return record

    def _write_markdown_report(self, record: Dict[str, Any], path: Path) -> None:
        lines = []
        lines.append(f"# Extraction Report: {record['source_file']}\n")
        lines.append(f"- **Overall Confidence**: {record['extraction_report']['overall_confidence']}")
        lines.append(f"- **Requires Human Review**: {record['extraction_report']['requires_human_review']}")
        lines.append(f"- **OCR Engine**: {record['extraction_report']['ocr_engine']}\n")

        lines.append("## Case Information")
        case = record["case"]
        lines.append(f"- **Court Name**: {case.get('court_name')}")
        lines.append(f"- **Court Location**: {case.get('court_location')}")
        lines.append(f"- **Case Number**: {case.get('case_number') or '*(Blank on filing)*'}")
        lines.append(f"- **Filing Date**: {case.get('filing_date') or '*(Not stated)*'}")
        if case.get("notice_issue_date"):
            lines.append(f"- **Court Notice Issue Date**: {case.get('notice_issue_date')}")
        if case.get("next_hearing_date"):
            lines.append(f"- **Next Hearing Date**: {case.get('next_hearing_date')}")
        lines.append(f"- **Claim Amount**: ₹ {case.get('claim_amount_inr') or '*(Not stated)*'}")
        lines.append(f"- **Evidence (Page {case.get('source_page')})**: `{case.get('source_evidence')}`\n")

        lines.append("## Vehicle Information")
        veh = record["vehicle"]
        lines.append(f"- **Registration Number**: {veh.get('registration_number')}")
        lines.append(f"- **Vehicle Type**: {veh.get('vehicle_type')}")
        lines.append(f"- **Evidence (Page {veh.get('source_page')})**: `{veh.get('source_evidence')}`\n")

        lines.append("## Accident Information")
        acc = record["accident"]
        lines.append(f"- **Accident Date**: {acc.get('date')}")
        lines.append(f"- **Accident Time**: {acc.get('time')}")
        lines.append(f"- **Accident Location**: {acc.get('location')}")
        lines.append(f"- **Police Station**: {acc.get('police_station')}")
        lines.append(f"- **Crime / FIR No**: {acc.get('crime_number')}")
        lines.append(f"- **Evidence (Page {acc.get('source_page')})**: `{acc.get('source_evidence')}`\n")

        lines.append("## Identified Parties")
        for i, party in enumerate(record["parties"], 1):
            lines.append(f"### Party {i}: {party['role'].upper()}")
            lines.append(f"- **Hindi Name**: {party.get('name_hindi') or '*(Blank / Unspecified)*'}")
            lines.append(f"- **English Transliteration**: {party.get('name_english') or '*(None)*'}")
            if party.get("address_line1"):
                lines.append(f"- **Address**: {party.get('address_line1')}, {party.get('address_line2') or ''}")
            if party.get("cc_line"):
                lines.append(f"- **CC Line**: {party.get('cc_line')}")
            lines.append(f"- **Confidence**: {party.get('confidence')}")
            if party.get("notes"):
                lines.append(f"- **Notes**: {party.get('notes')}")
            lines.append(f"- **Evidence (Page {party.get('source_page')})**: `{party.get('source_evidence')}`\n")

        if record['extraction_report']['missing_fields']:
            lines.append("## Missing / Unspecified Fields")
            for mf in record['extraction_report']['missing_fields']:
                lines.append(f"- `{mf}`")
            lines.append("")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
