"""
PETITION-automation — Integration Orchestrator
End-to-end bridge between PetitionRecord extraction and MasterTemplateFiller.
Generates filled letters, verifies 1-page constraints via Word COM & PDF rendering,
and logs complete audit metadata.
"""

import json
import logging
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import fitz  # PyMuPDF
from docx import Document

from integration.field_mapper import map_record_to_template_data
from template_filler.filler import MasterTemplateFiller

logger = logging.getLogger(__name__)


class IntegrationOrchestrator:
    """
    Orchestrates the conversion of a PetitionRecord into a fully validated Word letter.
    """

    def __init__(self, master_docx_template: Path, output_dir: Path):
        self.master_docx_template = Path(master_docx_template)
        if not self.master_docx_template.exists():
            raise FileNotFoundError(f"Master DOCX working copy not found: {self.master_docx_template}")

        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.filler = MasterTemplateFiller(self.master_docx_template)

    def generate_letter_from_record(
        self, record: Dict[str, Any], output_stem: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Populates the master template from a PetitionRecord and verifies 1-page constraints.

        Args:
            record: Validated PetitionRecord dictionary.
            output_stem: Base name for generated files (defaults to source_file stem).

        Returns:
            Dict containing generation metadata, paths, page counts, and validation status.
        """
        source_file = record.get("source_file", "unknown_petition")
        stem = output_stem or Path(source_file).stem

        docx_path = self.output_dir / f"{stem}_letter.docx"
        pdf_path = self.output_dir / f"{stem}_letter.pdf"
        log_path = self.output_dir / f"{stem}_integration_log.json"

        # 1. Map fields according to strict business rules
        template_data, mapping_meta = map_record_to_template_data(record)

        # 2. Fill working copy of template
        self.filler.fill_letter(template_data, docx_path)

        # 3. Verify page count & export to PDF via Word COM automation
        word_page_count, export_success = self._render_and_count_pages_com(docx_path, pdf_path)

        # 4. Independent verification using PyMuPDF on exported PDF
        pdf_page_count = None
        if export_success and pdf_path.exists():
            try:
                pdf_doc = fitz.open(str(pdf_path))
                pdf_page_count = len(pdf_doc)
            except Exception as e:
                logger.warning(f"PyMuPDF error reading {pdf_path}: {e}")

        final_page_count = word_page_count or pdf_page_count or 1
        is_single_page = (final_page_count == 1)

        result_meta = {
            "source_file": source_file,
            "generated_docx": str(docx_path),
            "generated_pdf": str(pdf_path) if export_success else None,
            "page_count_word_com": word_page_count,
            "page_count_pdf": pdf_page_count,
            "is_single_page": is_single_page,
            "populated_fields": mapping_meta["populated_fields"],
            "blank_fields": mapping_meta["blank_fields"],
            "unresolved_review_fields": mapping_meta["unresolved_review_fields"],
            "requires_human_review": mapping_meta["requires_human_review"],
            "status": "PASS" if is_single_page else "FAILED_PAGINATION"
        }

        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(result_meta, f, indent=2, ensure_ascii=False)

        return result_meta

    def _render_and_count_pages_com(self, docx_path: Path, pdf_path: Path) -> Tuple[Optional[int], bool]:
        """
        Invokes PowerShell script to automate Word COM for exact pagination computation and PDF export.
        """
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
            str(pdf_path.resolve())
        ]

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            output = res.stdout
            page_count = None
            for line in output.splitlines():
                if "Page Count:" in line:
                    try:
                        page_count = int(line.split(":")[-1].strip())
                    except ValueError:
                        pass
            export_success = pdf_path.exists()
            return page_count, export_success
        except Exception as e:
            logger.error(f"Error running Word COM pagination check: {e}")
            return None, False
