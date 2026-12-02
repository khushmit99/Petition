"""
Integration tests for Phase 5 Controlled Production Readiness.
Tests controlled pilot execution, duplicate detection, failure isolation,
recovery checkpoints, and directory structure separation.
"""

import json
import shutil
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from production.cli import auto_blank_review_decisions
from production.hash_registry import HashRegistry
from production.stages import DocumentStage
from production.workflow import ProductionWorkflow
from validator.validator import MASTER_BASELINE_SHA256, PetitionValidator


class TestPhase5ProductionIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.samples_dir = REPO_ROOT / "samples"
        cls.test_output_dir = REPO_ROOT / "output" / "test_phase5"
        cls.test_output_dir.mkdir(parents=True, exist_ok=True)
        cls.registry_file = cls.test_output_dir / "test_hash_registry.json"

        # Pre-load known validated records from Phase 3 to avoid re-running slow OCR in test
        cls.cached_records = {}
        for stem in ["petition_copy_19", "petition_copy_5_1", "23362_petition"]:
            p = REPO_ROOT / "output" / "test_phase3" / f"{stem}_record.json"
            if p.exists():
                with open(p, "r", encoding="utf-8") as f:
                    cls.cached_records[f"{stem}.pdf"] = json.load(f)

    def test_01_master_and_sample_hashes_unaltered(self):
        """Verifies master template and sample files remain identical to baseline."""
        master_doc = REPO_ROOT / "templates" / "master_template.doc"
        val = PetitionValidator.validate_master_template_hash(master_doc)
        self.assertTrue(val.passed, f"Master template hash changed: {val.issues}")

        expected_sample_hashes = {
            "petition_copy_19.pdf": "4E25F83AF623DD81FDDDBAC1AA7BA0BCE824E6DE2AEAC5F24C84A896DDDED445",
            "petition_copy_5_1.pdf": "C6A09F5B5631F7259A5518EF2C9DED2394DFCAA15F3BEF207A36AC25A27C8233",
            "23362_petition.pdf": "94BAFE2A7C513299671D2AE77CD0F5E5B61BDDCE7651CAAFC50EC864D4851B5D"
        }
        for name, expected_hash in expected_sample_hashes.items():
            sample_path = self.samples_dir / name
            self.assertTrue(sample_path.exists(), f"Sample file missing: {name}")
            calculated = HashRegistry.calculate_sha256(sample_path)
            self.assertEqual(calculated, expected_hash, f"Hash changed for sample {name}")

    def test_02_controlled_pilot_execution(self):
        """Executes controlled pilot across the 3 sample petitions."""
        pilot_files = [
            self.samples_dir / "petition_copy_19.pdf",
            self.samples_dir / "petition_copy_5_1.pdf",
            self.samples_dir / "23362_petition.pdf"
        ]

        workflow = ProductionWorkflow(
            base_output_dir=self.test_output_dir / "runs",
            registry_path=self.registry_file,
            run_id="pilot_integration_run",
            dry_run=False,
            allow_reprocess_duplicates=True
        )

        summary = workflow.run_batch(
            pdf_paths=pilot_files,
            review_decision_callback=auto_blank_review_decisions,
            cached_records=self.cached_records
        )

        self.assertEqual(summary["total_documents"], 3)
        self.assertEqual(summary["accepted_count"], 3)
        self.assertEqual(summary["rejected_count"], 0)

        # Check directory structure separation
        run_dir = self.test_output_dir / "runs" / "pilot_integration_run"
        self.assertTrue((run_dir / "extracted_json").exists())
        self.assertTrue((run_dir / "generated_letters").exists())
        self.assertTrue((run_dir / "audit_logs").exists())
        self.assertTrue((run_dir / "rendered_pages").exists())

        # Check that manifest and summary exist
        self.assertTrue((run_dir / "audit_logs" / "run_manifest.json").exists())
        self.assertTrue((run_dir / "audit_logs" / "run_summary.md").exists())
        self.assertTrue((run_dir / "audit_logs" / "checkpoint.json").exists())

        # Check that all 3 generated letters have both docx and pdf, and 150 DPI render
        for chk in summary["checkpoints"].values():
            self.assertIsNotNone(chk["generated_docx_path"])
            self.assertIsNotNone(chk["generated_pdf_path"])
            self.assertIsNotNone(chk["rendered_image_path"])
            self.assertTrue(Path(chk["generated_docx_path"]).exists())
            self.assertTrue(Path(chk["generated_pdf_path"]).exists())
            self.assertTrue(Path(chk["rendered_image_path"]).exists())

    def test_03_duplicate_detection(self):
        """Tests that subsequent run detects duplicates recorded in registry."""
        registry = HashRegistry(self.registry_file)
        sample19 = self.samples_dir / "petition_copy_19.pdf"
        h = HashRegistry.calculate_sha256(sample19)
        dup = registry.check_duplicate(h)
        self.assertIsNotNone(dup)
        self.assertEqual(dup["filename"], "petition_copy_19.pdf")
        self.assertEqual(dup["status"], "ACCEPTED")

    def test_04_failure_isolation_simulation(self):
        """Tests that a failing or corrupt document does not crash or corrupt other documents."""
        corrupt_pdf = self.test_output_dir / "corrupt_test.pdf"
        corrupt_pdf.write_bytes(b"NOT A REAL PDF FILE")

        normal_file = self.samples_dir / "petition_copy_19.pdf"

        workflow = ProductionWorkflow(
            base_output_dir=self.test_output_dir / "runs",
            registry_path=self.registry_file,
            run_id="failure_isolation_run",
            dry_run=False,
            allow_reprocess_duplicates=True
        )

        # Process corrupt file with dummy record that fails validation
        bad_record = {"source_file": "corrupt_test.pdf"}  # missing sections
        chk_bad = workflow.process_document(corrupt_pdf, cached_record=bad_record)
        self.assertEqual(chk_bad.current_stage, DocumentStage.STAGE_7_FINAL_REJECTED.value)

        # Process valid file immediately after - must succeed unaffected
        chk_good = workflow.process_document(
            normal_file,
            review_decision_callback=auto_blank_review_decisions,
            cached_record=self.cached_records.get("petition_copy_19.pdf")
        )
        self.assertEqual(chk_good.current_stage, DocumentStage.STAGE_7_FINAL_ACCEPTED.value)


if __name__ == "__main__":
    unittest.main()
