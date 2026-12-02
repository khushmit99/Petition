"""
PETITION-automation — Controlled Production CLI
Provides a command-line interface for safe single-document or pilot batch execution,
duplicate inspection, review resolution, and dry-run validation.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SRC_ROOT = Path(__file__).resolve().parent.parent
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from production.excel_workflow import (
    DEFAULT_EXCEL_OUTPUT_PATH,
    DEFAULT_INPUT_PDF_DIR,
    DEFAULT_RUN_DIR,
    ensure_user_folders,
    extract_to_excel,
    generate_from_excel,
)
from production.hash_registry import HashRegistry
from production.review_manager import ReviewItem, ReviewManager
from production.workflow import ProductionWorkflow


def prompt_review_decisions(items: List[ReviewItem], filename: str) -> Tuple[bool, List[Dict[str, Any]]]:
    """
    Presents unresolved items to the user via terminal and records decisions.
    """
    print(ReviewManager.format_review_prompt(items, filename))
    decisions = []

    for idx, item in enumerate(items, 1):
        print(f"\nItem [{idx}/{len(items)}]: {item.field}")
        print(f"Current Value: {item.current_value}")
        print(f"Evidence: \"{item.evidence}\" (Page {item.source_page or 'N/A'})")
        print(f"Recommended: {item.recommended_action}")
        print("Options: [1] Approve recommended (leave blank/as-is)  [2] Enter custom correction  [3] Reject document")
        
        choice = input("Select option [1/2/3] (default 1): ").strip()
        if choice == "3":
            print(f"User rejected document {filename}.")
            return False, decisions
        elif choice == "2":
            corrected = input("Enter corrected value: ").strip()
            decisions.append({
                "field": item.field,
                "action": "USER_CORRECTED",
                "corrected_value": corrected,
                "original_value": item.current_value
            })
        else:
            decisions.append({
                "field": item.field,
                "action": "APPROVED_RECOMMENDED",
                "original_value": item.current_value
            })

    return True, decisions


def auto_blank_review_decisions(items: List[ReviewItem], filename: str) -> Tuple[bool, List[Dict[str, Any]]]:
    """
    Automatically confirms the safe default (leave blank per R3-02, no silent guesses).
    Used for automated pilot verification.
    """
    decisions = []
    for item in items:
        decisions.append({
            "field": item.field,
            "action": "APPROVED_LEAVE_BLANK_PER_R3_02",
            "original_value": item.current_value,
            "reason": item.reason
        })
    return True, decisions


def _run_extract_to_excel(args: argparse.Namespace) -> None:
    ensure_user_folders()
    files_to_process: List[Path] = []
    if args.files:
        files_to_process.extend(Path(f) for f in args.files)
    else:
        folder = Path(args.folder) if args.folder else DEFAULT_INPUT_PDF_DIR
        if not folder.is_dir():
            print(f"Error: Folder not found: {folder}")
            sys.exit(1)
        pdf_list = sorted(folder.glob("*.pdf"))
        if not pdf_list:
            print(f"No PDF files found in: {folder.resolve()}")
            print(f"-> Step 1: Copy your petition PDF files into the '{folder.name}' folder and run Stage A again.")
            return
        files_to_process.extend(pdf_list)

    for f in files_to_process:
        if not f.exists():
            print(f"Error: File not found: {f}")
            sys.exit(1)

    res = extract_to_excel(
        pdf_paths=files_to_process,
        output_excel_path=Path(args.output),
        cache_dir=Path(args.cache_dir) if args.cache_dir else None,
    )
    print(f"Total PDFs: {res['total_pdfs']} | Master Review Excel: {res['excel_path']}")


def _run_generate_from_excel(args: argparse.Namespace) -> None:
    ensure_user_folders()
    excel_path = Path(args.excel)
    if not excel_path.exists():
        print(f"Error: Excel file not found: {excel_path.resolve()}")
        print("-> Run Stage A first: python src/production/cli.py extract-to-excel")
        sys.exit(1)

    res = generate_from_excel(
        excel_path=excel_path,
        run_dir=Path(args.run_dir),
        include_ready=args.include_ready,
    )
    print(f"Generated Letters: {res['generated_count']} | Skipped Rows: {res['skipped_count']}")
    print(f"Master Template SHA-256: {res['master_template_sha256_verified']}")


def build_excel_cli_parser() -> argparse.ArgumentParser:
    sub_parser = argparse.ArgumentParser(description="PETITION-automation Excel-First CLI")
    subparsers = sub_parser.add_subparsers(dest="command", required=True)

    p_ext = subparsers.add_parser("extract-to-excel", help="Stage A: Extract PDFs into Master Review Excel (.xlsx)")
    p_ext.add_argument("--files", nargs="+", help="One or more PDF file paths")
    p_ext.add_argument(
        "--folder",
        type=str,
        default=None,
        help=f"Folder containing PDF files (default: {DEFAULT_INPUT_PDF_DIR.as_posix()})",
    )
    p_ext.add_argument(
        "--output",
        type=str,
        default=str(DEFAULT_EXCEL_OUTPUT_PATH),
        help=f"Output path for review Excel (default: {DEFAULT_EXCEL_OUTPUT_PATH.as_posix()})",
    )
    p_ext.add_argument("--cache-dir", type=str, default=None, help="Optional directory with cached *_record.json files")

    p_gen = subparsers.add_parser("generate-from-excel", help="Stage B: Generate 1-page letters from verified Excel")
    p_gen.add_argument(
        "--excel",
        type=str,
        default=str(DEFAULT_EXCEL_OUTPUT_PATH),
        help=f"Path to verified Excel (default: {DEFAULT_EXCEL_OUTPUT_PATH.as_posix()})",
    )
    p_gen.add_argument(
        "--run-dir",
        type=str,
        default=str(DEFAULT_RUN_DIR),
        help=f"Output directory for generated letters and logs (default: {DEFAULT_RUN_DIR.as_posix()})",
    )
    p_gen.add_argument("--include-ready", action="store_true", help="Also process rows marked READY (in addition to APPROVED)")
    return sub_parser


def main():
    if len(sys.argv) > 1 and sys.argv[1] in {"extract-to-excel", "generate-from-excel"}:
        sub_parser = build_excel_cli_parser()
        sub_args = sub_parser.parse_args()
        if sub_args.command == "extract-to-excel":
            _run_extract_to_excel(sub_args)
        else:
            _run_generate_from_excel(sub_args)
        return

    parser = argparse.ArgumentParser(description="PETITION-automation Controlled Production Runner")
    parser.add_argument("--files", nargs="+", help="Specific PDF file path(s) to process")
    parser.add_argument("--pilot", action="store_true", help="Run controlled pilot across existing sample files")
    parser.add_argument("--dry-run", action="store_true", help="Dry-run mode: extract and validate only, no letters generated")
    parser.add_argument("--auto-review-blank", action="store_true", help="Automatically approve leaving flagged fields blank per R3-02")
    parser.add_argument("--interactive", action="store_true", help="Prompt for interactive review on flagged fields")
    parser.add_argument("--allow-duplicates", action="store_true", help="Reprocess files even if already recorded in registry")
    parser.add_argument("--cache-dir", type=str, default=None, help="Directory containing previously extracted JSON records")

    args = parser.parse_args()

    files_to_process: List[Path] = []
    if args.pilot:
        samples_dir = Path("samples")
        files_to_process = [
            samples_dir / "petition_copy_19.pdf",
            samples_dir / "petition_copy_5_1.pdf",
            samples_dir / "23362_petition.pdf"
        ]
    elif args.files:
        files_to_process = [Path(f) for f in args.files]
    else:
        print("Error: Specify either --pilot or --files <path...>")
        sys.exit(1)

    # Verify input files exist
    for f in files_to_process:
        if not f.exists():
            print(f"Error: File not found: {f}")
            sys.exit(1)

    callback = None
    if args.interactive:
        callback = prompt_review_decisions
    elif args.auto_review_blank:
        callback = auto_blank_review_decisions

    workflow = ProductionWorkflow(
        dry_run=args.dry_run,
        allow_reprocess_duplicates=args.allow_duplicates,
        cache_dir=Path(args.cache_dir) if args.cache_dir else None
    )

    summary = workflow.run_batch(
        pdf_paths=files_to_process,
        review_decision_callback=callback
    )

    print("\n--- RUN FINISHED ---")
    print(f"Run ID: {summary['run_id']}")
    print(f"Total: {summary['total_documents']} | Accepted: {summary['accepted_count']} | Blocked: {summary['review_blocked_count']} | Rejected: {summary['rejected_count']}")
    print(f"Manifest saved to: output/runs/{summary['run_id']}/audit_logs/run_manifest.json")


if __name__ == "__main__":
    main()
