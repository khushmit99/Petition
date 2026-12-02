"""
PETITION-automation — Controlled Production Workflow
Coordinates safe document intake, independent stage tracking, review gates,
template generation, and visual output verification.
"""

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import fitz  # PyMuPDF

from extractor.pipeline import ExtractionPipeline
from integration.orchestrator import IntegrationOrchestrator
from production.hash_registry import HashRegistry
from production.review_manager import ReviewItem, ReviewManager
from production.stages import CheckpointManager, DocumentCheckpoint, DocumentStage
from validator.validator import MASTER_BASELINE_SHA256, PetitionValidator

logger = logging.getLogger(__name__)


class ProductionWorkflow:
    """
    Controlled Production Workflow engine.
    Ensures zero concurrency, independent stage recovery, hash verification,
    and strict human review gating.
    """

    def __init__(
        self,
        base_output_dir: Path = Path("output/runs"),
        master_doc_path: Path = Path("templates/master_template.doc"),
        working_master_docx: Optional[Path] = None,
        registry_path: Path = Path("logs/file_hash_registry.json"),
        run_id: Optional[str] = None,
        dry_run: bool = False,
        allow_reprocess_duplicates: bool = False,
        cache_dir: Optional[Path] = None
    ):
        self.dry_run = dry_run
        self.allow_reprocess_duplicates = allow_reprocess_duplicates
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.run_id = run_id or f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        self.run_dir = Path(base_output_dir) / self.run_id
        self.extracted_json_dir = self.run_dir / "extracted_json"
        self.generated_letters_dir = self.run_dir / "generated_letters"
        self.audit_logs_dir = self.run_dir / "audit_logs"
        self.rendered_pages_dir = self.run_dir / "rendered_pages"

        for d in [self.extracted_json_dir, self.generated_letters_dir, self.audit_logs_dir, self.rendered_pages_dir]:
            d.mkdir(parents=True, exist_ok=True)

        self.master_doc_path = Path(master_doc_path)
        self.hash_registry = HashRegistry(registry_path)
        self.checkpoint_manager = CheckpointManager(self.audit_logs_dir / "checkpoint.json")

        # Working copy of master template for python-docx filling
        # The working copy never touches templates/master_template.doc
        if working_master_docx:
            self.working_master_docx = Path(working_master_docx)
        elif Path("output/test_phase2/master_template_inspect.docx").exists():
            self.working_master_docx = Path("output/test_phase2/master_template_inspect.docx")
        else:
            self.working_master_docx = Path("templates/master_template 1.docx")

        if not self.working_master_docx.exists():
            raise FileNotFoundError(f"Working master DOCX not found at {self.working_master_docx}")

        self.extractor = ExtractionPipeline(output_dir=self.extracted_json_dir)
        self.orchestrator = IntegrationOrchestrator(
            master_docx_template=self.working_master_docx,
            output_dir=self.generated_letters_dir
        )

    def verify_master_template_hash(self) -> bool:
        """Verifies that the original master template file is pristine."""
        res = PetitionValidator.validate_master_template_hash(self.master_doc_path)
        if not res.passed:
            logger.critical(f"Master template hash mismatch: {res.issues}")
            return False
        return True

    def process_document(
        self,
        input_pdf_path: Path,
        review_decision_callback: Optional[Callable[[List[ReviewItem], str], Tuple[bool, List[Dict[str, Any]]]]] = None,
        cached_record: Optional[Dict[str, Any]] = None
    ) -> DocumentCheckpoint:
        """
        Executes all 7 lifecycle stages for a single document sequentially.
        """
        input_pdf = Path(input_pdf_path)
        if not input_pdf.exists():
            raise FileNotFoundError(f"Input PDF does not exist: {input_pdf}")

        # STAGE 1: Input Verified
        sha256 = HashRegistry.calculate_sha256(input_pdf)
        doc_id = f"DOC_{sha256[:8]}"

        existing_chk = self.checkpoint_manager.get_checkpoint(doc_id)
        if existing_chk and existing_chk.current_stage == DocumentStage.STAGE_7_FINAL_ACCEPTED.value:
            if not self.allow_reprocess_duplicates:
                print(f"[{doc_id}] Already completed in this run. Skipping.")
                return existing_chk

        chk = existing_chk or DocumentCheckpoint(
            doc_id=doc_id,
            source_file=input_pdf.name,
            sha256=sha256,
            current_stage=DocumentStage.STAGE_1_INPUT_VERIFIED.value
        )

        dup = self.hash_registry.check_duplicate(sha256)
        is_duplicate = dup is not None
        chk.record_stage(
            DocumentStage.STAGE_1_INPUT_VERIFIED,
            "SUCCESS",
            {
                "sha256": sha256,
                "file_size": input_pdf.stat().st_size,
                "is_duplicate_from_prior_run": is_duplicate,
                "prior_run_info": dup
            }
        )
        self.checkpoint_manager.save_checkpoint(chk)

        # STAGE 2: Extraction Completed
        record = cached_record
        if record is None:
            # Check if extracted JSON already exists in run
            candidate_json = self.extracted_json_dir / f"{input_pdf.stem}_record.json"
            if candidate_json.exists():
                with open(candidate_json, "r", encoding="utf-8") as f:
                    record = json.load(f)
            elif self.cache_dir and (self.cache_dir / f"{input_pdf.stem}_record.json").exists():
                with open(self.cache_dir / f"{input_pdf.stem}_record.json", "r", encoding="utf-8") as f:
                    record = json.load(f)
                # Save a copy into current run's extracted_json directory
                with open(candidate_json, "w", encoding="utf-8") as f:
                    json.dump(record, f, indent=2, ensure_ascii=False)
            else:
                record = self.extractor.process_pdf(input_pdf)

        chk.extraction_json_path = str(self.extracted_json_dir / f"{input_pdf.stem}_record.json")
        chk.record_stage(
            DocumentStage.STAGE_2_EXTRACTION_COMPLETED,
            "SUCCESS",
            {"source_file": record.get("source_file"), "overall_confidence": record.get("extraction_report", {}).get("overall_confidence")}
        )
        self.checkpoint_manager.save_checkpoint(chk)

        # STAGE 3: Validation Completed
        val_result = PetitionValidator.validate_petition_record(record)
        chk.record_stage(
            DocumentStage.STAGE_3_VALIDATION_COMPLETED,
            "SUCCESS" if val_result.passed else "FAILED",
            val_result.to_dict()
        )
        self.checkpoint_manager.save_checkpoint(chk)

        # STAGE 4: Human Review Required, if applicable
        review_items = ReviewManager.identify_unresolved_fields(record)
        has_unresolved = len(review_items) > 0 or record.get("extraction_report", {}).get("requires_human_review", False)

        if has_unresolved:
            chk.record_stage(
                DocumentStage.STAGE_4_HUMAN_REVIEW_REQUIRED,
                "PENDING_REVIEW",
                {"unresolved_items": [i.to_dict() for i in review_items]}
            )
            self.checkpoint_manager.save_checkpoint(chk)

            # Check review callback / approval
            if review_decision_callback:
                approved, decisions = review_decision_callback(review_items, input_pdf.name)
                chk.review_decisions = decisions
                if not approved:
                    chk.record_stage(
                        DocumentStage.STAGE_7_FINAL_REJECTED,
                        "REJECTED_BY_REVIEWER",
                        {"reason": "Human reviewer did not approve document generation."}
                    )
                    self.checkpoint_manager.save_checkpoint(chk)
                    return chk
            else:
                # Without callback/explicit approval, we CANNOT generate letter
                chk.record_stage(
                    DocumentStage.STAGE_7_FINAL_REJECTED,
                    "REVIEW_BLOCKED",
                    {"reason": "Document has unresolved review flags and no explicit human approval was provided."}
                )
                self.checkpoint_manager.save_checkpoint(chk)
                return chk

        # If dry run, stop here cleanly
        if self.dry_run:
            chk.record_stage(
                DocumentStage.STAGE_7_FINAL_ACCEPTED,
                "DRY_RUN_COMPLETED",
                {"note": "Dry run succeeded; letter generation skipped per request."}
            )
            self.checkpoint_manager.save_checkpoint(chk)
            return chk

        # Verify master template hash before modifying anything
        if not self.verify_master_template_hash():
            chk.record_stage(
                DocumentStage.STAGE_7_FINAL_REJECTED,
                "ABORTED_MASTER_HASH_MISMATCH",
                {"reason": "Master template hash modified!"}
            )
            self.checkpoint_manager.save_checkpoint(chk)
            return chk

        # STAGE 5: Letter Generated
        out_stem = f"{doc_id}_{input_pdf.stem}"
        gen_meta = self.orchestrator.generate_letter_from_record(record, output_stem=out_stem)
        chk.generated_docx_path = gen_meta["generated_docx"]
        chk.generated_pdf_path = gen_meta["generated_pdf"]

        chk.record_stage(
            DocumentStage.STAGE_5_LETTER_GENERATED,
            "SUCCESS",
            {"docx": chk.generated_docx_path, "pdf": chk.generated_pdf_path}
        )
        self.checkpoint_manager.save_checkpoint(chk)

        # STAGE 6: DOCX/PDF Rendering Verified
        # Open PDF via PyMuPDF and check page count + render 150 DPI page image
        pdf_path = Path(chk.generated_pdf_path) if chk.generated_pdf_path else None
        render_success = False
        pdf_page_count = 0
        img_out = None

        if pdf_path and pdf_path.exists():
            try:
                doc = fitz.open(str(pdf_path))
                pdf_page_count = len(doc)
                if pdf_page_count == 1:
                    pix = doc[0].get_pixmap(dpi=150)
                    img_out = self.rendered_pages_dir / f"{out_stem}_page_1.png"
                    pix.save(str(img_out))
                    chk.rendered_image_path = str(img_out)
                    render_success = True
            except Exception as e:
                logger.error(f"Error rendering PDF: {e}")

        chk.record_stage(
            DocumentStage.STAGE_6_RENDERING_VERIFIED,
            "SUCCESS" if render_success else "FAILED",
            {
                "pdf_page_count": pdf_page_count,
                "is_single_page": pdf_page_count == 1,
                "rendered_image": str(img_out) if img_out else None
            }
        )
        self.checkpoint_manager.save_checkpoint(chk)

        # STAGE 7: Final Output Accepted or Rejected
        qa_result = PetitionValidator.validate_output_letter(
            docx_path=Path(chk.generated_docx_path),
            pdf_path=pdf_path,
            master_template_path=self.master_doc_path
        )

        if qa_result.passed and render_success and pdf_page_count == 1:
            chk.record_stage(DocumentStage.STAGE_7_FINAL_ACCEPTED, "SUCCESS", qa_result.to_dict())
            self.hash_registry.register_file(
                input_pdf, sha256, self.run_id, doc_id, "ACCEPTED"
            )
        else:
            chk.record_stage(DocumentStage.STAGE_7_FINAL_REJECTED, "FAILED", qa_result.to_dict())
            chk.errors.append("Output letter failed QA or pagination constraints.")

        self.checkpoint_manager.save_checkpoint(chk)
        return chk

    def run_batch(
        self,
        pdf_paths: List[Path],
        review_decision_callback: Optional[Callable[[List[ReviewItem], str], Tuple[bool, List[Dict[str, Any]]]]] = None,
        cached_records: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Executes controlled run across user-selected PDF files.
        Concurrently is strictly forbidden; processes sequentially.
        """
        # Pre-flight check
        if not self.verify_master_template_hash():
            raise RuntimeError("ABORTED: Master template hash has changed!")

        cached_records = cached_records or {}
        summary = {
            "run_id": self.run_id,
            "start_time": datetime.now().isoformat(),
            "dry_run": self.dry_run,
            "total_documents": len(pdf_paths),
            "accepted_count": 0,
            "rejected_count": 0,
            "review_blocked_count": 0,
            "checkpoints": {}
        }

        print(f"\n=======================================================")
        print(f" CONTROLLED PRODUCTION RUN: {self.run_id}")
        print(f" Mode: {'DRY RUN' if self.dry_run else 'FULL GENERATION'}")
        print(f" Files Selected: {len(pdf_paths)}")
        for idx, p in enumerate(pdf_paths, 1):
            print(f"   [{idx}] {Path(p).name} ({Path(p).stat().st_size} bytes)")
        print(f"=======================================================\n")

        for p in pdf_paths:
            p = Path(p)
            print(f"--> Processing: {p.name}...")
            cached = cached_records.get(p.name)
            chk = self.process_document(
                input_pdf_path=p,
                review_decision_callback=review_decision_callback,
                cached_record=cached
            )
            summary["checkpoints"][chk.doc_id] = chk.to_dict()

            if chk.current_stage == DocumentStage.STAGE_7_FINAL_ACCEPTED.value:
                summary["accepted_count"] += 1
                print(f"    RESULT: ACCEPTED ({chk.doc_id})\n")
            elif "REVIEW_BLOCKED" in str(chk.completed_stages[-1].get("status")):
                summary["review_blocked_count"] += 1
                print(f"    RESULT: BLOCKED (Awaiting Human Review) ({chk.doc_id})\n")
            else:
                summary["rejected_count"] += 1
                print(f"    RESULT: REJECTED / FAILED ({chk.doc_id})\n")

        summary["end_time"] = datetime.now().isoformat()

        # Save manifest & markdown summary
        manifest_path = self.audit_logs_dir / "run_manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        summary_md_path = self.audit_logs_dir / "run_summary.md"
        self._write_run_summary_md(summary, summary_md_path)

        return summary

    def _write_run_summary_md(self, summary: Dict[str, Any], path: Path) -> None:
        lines = [
            f"# Controlled Production Run Summary: {summary['run_id']}\n",
            f"- **Start Time**: {summary['start_time']}",
            f"- **End Time**: {summary['end_time']}",
            f"- **Mode**: {'DRY RUN' if summary['dry_run'] else 'FULL GENERATION'}",
            f"- **Total Documents**: {summary['total_documents']}",
            f"- **Accepted**: {summary['accepted_count']}",
            f"- **Blocked on Review**: {summary['review_blocked_count']}",
            f"- **Rejected**: {summary['rejected_count']}\n",
            "## Document Details\n"
        ]
        for doc_id, chk in summary["checkpoints"].items():
            lines.append(f"### Document {doc_id} (`{chk['source_file']}`)")
            lines.append(f"- **Final Stage**: {chk['current_stage']}")
            lines.append(f"- **SHA-256**: `{chk['sha256']}`")
            if chk.get("generated_docx_path"):
                lines.append(f"- **DOCX**: `{chk['generated_docx_path']}`")
            if chk.get("generated_pdf_path"):
                lines.append(f"- **PDF**: `{chk['generated_pdf_path']}`")
            if chk.get("rendered_image_path"):
                lines.append(f"- **Visual Render**: `{chk['rendered_image_path']}`")
            if chk.get("review_decisions"):
                lines.append(f"- **Review Decisions**: {len(chk['review_decisions'])} recorded")
            lines.append("")

        with open(path, "w", encoding="utf-8") as f:
            lines_str = "\n".join(lines)
            f.write(lines_str)
