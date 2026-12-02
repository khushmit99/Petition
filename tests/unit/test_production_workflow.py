"""
Unit tests for Controlled Production Workflow, Hash Registry, Review Safeguards,
and Stage Checkpointing.
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from production.hash_registry import HashRegistry
from production.review_manager import ReviewItem, ReviewManager
from production.stages import CheckpointManager, DocumentCheckpoint, DocumentStage
from production.workflow import ProductionWorkflow


class TestProductionWorkflow(unittest.TestCase):

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp(prefix="test_prod_workflow_"))
        self.registry_file = self.test_dir / "test_registry.json"
        self.checkpoint_file = self.test_dir / "test_checkpoint.json"

    def tearDown(self):
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_hash_registry_and_duplicate_detection(self):
        dummy_file = self.test_dir / "dummy.pdf"
        dummy_file.write_bytes(b"%PDF-1.4 test dummy content")

        registry = HashRegistry(self.registry_file)
        h = registry.calculate_sha256(dummy_file)
        self.assertTrue(len(h) == 64)

        # Before registration
        self.assertIsNone(registry.check_duplicate(h))

        # Register
        registry.register_file(dummy_file, h, "RUN_TEST", "DOC_01", "ACCEPTED")

        # Reload registry
        registry2 = HashRegistry(self.registry_file)
        dup = registry2.check_duplicate(h)
        self.assertIsNotNone(dup)
        self.assertEqual(dup["last_run_id"], "RUN_TEST")
        self.assertEqual(dup["doc_id"], "DOC_01")

    def test_stage_checkpoint_persistence(self):
        chk_mgr = CheckpointManager(self.checkpoint_file)
        chk = DocumentCheckpoint(
            doc_id="DOC_ABC",
            source_file="sample.pdf",
            sha256="1234567890ABCDEF",
            current_stage=DocumentStage.STAGE_1_INPUT_VERIFIED.value
        )
        chk.record_stage(DocumentStage.STAGE_1_INPUT_VERIFIED, "SUCCESS", {"info": "ok"})
        chk.record_stage(DocumentStage.STAGE_2_EXTRACTION_COMPLETED, "SUCCESS", {"fields": 10})
        chk_mgr.save_checkpoint(chk)

        # Reload from disk
        chk_mgr2 = CheckpointManager(self.checkpoint_file)
        loaded = chk_mgr2.get_checkpoint("DOC_ABC")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.current_stage, DocumentStage.STAGE_2_EXTRACTION_COMPLETED.value)
        self.assertEqual(len(loaded.completed_stages), 2)

    def test_review_manager_identification(self):
        # Case 23362 style: ambiguous vehicle, missing owner, ambiguous branch
        record_ambiguous = {
            "source_file": "23362_petition.pdf",
            "case": {"case_number": None, "source_page": 1, "source_evidence": "मो.दु.दा.नं. /2026"},
            "vehicle": {
                "registration_number": "",
                "review_flag": True,
                "raw_candidates": ["MP 11 NH 9244", "MP 44NH9244"],
                "source_page": 4,
                "notes": "Conflicting OCR readings"
            },
            "accident": {"date": "27/03/2026"},
            "parties": [
                {"role": "claimant", "name_hindi": "सुरेश", "confidence": 0.95},
                {"role": "insurance_company", "review_flag": True, "notes": "Indore vs Bhopal discrepancy"}
            ],
            "extraction_report": {"overall_confidence": 0.80, "requires_human_review": True}
        }

        items = ReviewManager.identify_unresolved_fields(record_ambiguous)
        field_names = [i.field for i in items]
        self.assertIn("recipient (vehicle_owner)", field_names)
        self.assertIn("vehicle.registration_number", field_names)
        self.assertIn("insurance_company.cc_line", field_names)
        self.assertIn("case.case_number", field_names)

    def test_workflow_dry_run_mode(self):
        dummy_pdf = self.test_dir / "sample_dry_run.pdf"
        dummy_pdf.write_bytes(b"%PDF-1.4 sample content")

        cached_rec = {
            "source_file": dummy_pdf.name,
            "case": {"case_number": "100/2026", "claim_number": "CLM-100"},
            "vehicle": {"registration_number": "MP-09-AA-1111"},
            "accident": {"date": "01/01/2026"},
            "parties": [
                {"role": "claimant", "name_hindi": "दिनेश", "name_english": "Dinesh", "confidence": 0.95},
                {"role": "vehicle_owner", "name_english": "Ramesh", "confidence": 0.90},
                {"role": "insurance_company", "name_kruti_dev": "chola", "confidence": 0.95}
            ],
            "extraction_report": {"overall_confidence": 0.95, "requires_human_review": False}
        }

        workflow = ProductionWorkflow(
            base_output_dir=self.test_dir / "runs",
            registry_path=self.registry_file,
            run_id="run_test_dry",
            dry_run=True
        )

        chk = workflow.process_document(
            input_pdf_path=dummy_pdf,
            cached_record=cached_rec
        )

        self.assertEqual(chk.current_stage, DocumentStage.STAGE_7_FINAL_ACCEPTED.value)
        # In dry run mode, letters are NOT generated
        self.assertIsNone(chk.generated_docx_path)
        self.assertIsNone(chk.generated_pdf_path)

    def test_workflow_review_gating_blocks_without_confirmation(self):
        dummy_pdf = self.test_dir / "sample_review_blocked.pdf"
        dummy_pdf.write_bytes(b"%PDF-1.4 sample review")

        record_with_flag = {
            "source_file": dummy_pdf.name,
            "case": {},
            "vehicle": {"registration_number": "", "review_flag": True, "notes": "Ambiguous"},
            "accident": {},
            "parties": [],
            "extraction_report": {"overall_confidence": 0.70, "requires_human_review": True}
        }

        workflow = ProductionWorkflow(
            base_output_dir=self.test_dir / "runs",
            registry_path=self.registry_file,
            run_id="run_test_gated",
            dry_run=False
        )

        # No callback provided -> must block letter generation
        chk = workflow.process_document(
            input_pdf_path=dummy_pdf,
            cached_record=record_with_flag,
            review_decision_callback=None
        )

        self.assertEqual(chk.current_stage, DocumentStage.STAGE_7_FINAL_REJECTED.value)
        self.assertIsNone(chk.generated_docx_path)
        last_stage = chk.completed_stages[-1]
        self.assertEqual(last_stage["status"], "REVIEW_BLOCKED")


if __name__ == "__main__":
    unittest.main()
