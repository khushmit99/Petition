# PETITION-automation

> **Hindi Motor-Accident Petition PDF Extraction & Word Letter Generation System**
> Firm: **Bangar's Associate**, Indore (Madhya Pradesh) — **Version 1.0.0 (Production Ready)**

---

## Quick Start: 3-Folder Daily Workflow

Everything you need runs around three standard folders (auto-created on startup):

| Step | Purpose | Exact Folder / File Path |
|---|---|---|
| **1. Drop PDFs** | Copy scanned Hindi MACT petition PDFs here (strictly read-only) | [`input_petitions/`](file:///c:/Users/Dell/Documents/GitHub/PETITION-automation/input_petitions) |
| **2. Verify & Approve Excel** | Open in Excel, edit amber cells if needed, set `Review_Status` = `APPROVED`, save (`Ctrl + S`) & close Excel | `output/excel_review/Master_Review_Upgraded.xlsx` |
| **3. Get Final Letters** | Collect strictly **1-page** Word (`.docx`) & PDF (`.pdf`) letters + logs | `output/runs/latest_letters/generated_letters/` |

**Two Ways to Run:**
- **Easy Launcher (Recommended):** Double-click **[run_petition.bat](file:///c:/Users/Dell/Documents/GitHub/PETITION-automation/run_petition.bat)** and press `Enter` to use the default paths.
- **Terminal Zero-Flag Commands:**
  ```powershell
  python src/production/cli.py extract-to-excel
  # -> Review & mark APPROVED in output\excel_review\Master_Review_Upgraded.xlsx, then:
  python src/production/cli.py generate-from-excel
  ```

---

## Overview

**PETITION-automation** is an accuracy-first, two-stage document-processing pipeline for motor-accident claims petitions in India:

1. **Stage A (`extract-to-excel`)**: Accepts scanned Hindi motor-accident petition PDFs (`300 DPI` dual-pass Tesseract OCR with pure-`hin` fallback), extracts structured fields across all 28 `Petitions_Master` columns with confidence scoring & audit citations, sets `Letter_Date` to today's system date (`DD-Mon-YYYY`), transliterates English recipient names/addresses cleanly, and outputs a review-ready Excel workbook (`Petitions_Master` + `Extraction_Audit`).
2. **Human Review**: Open the workbook in Excel, verify/edit any `NEEDS_REVIEW` cells, set `Generate_Insured_Letter` / `Generate_Driver_Letter` (`YES`/`NO`), and mark approved rows as `APPROVED`.
3. **Stage B (`generate-from-excel`)**: Treats the Excel workbook as the single source of truth, populates the `BANGAR'S ASSOCIATE` 134(c) Notice format (`Injury` or `Death` wording), converts Hindi strings accurately to **Kruti Dev 010**, removes instructional highlights, exports strictly **1-page** `.docx` + `.pdf` letters per approved recipient, and verifies QA-01 through QA-10 plus master template SHA-256 integrity.

---

## Quick Start (Windows One-Click Setup & Launcher)

### First-Time Setup (`setup.bat`)
1. Double-click **[setup.bat](file:///c:/Users/Dell/Documents/GitHub/PETITION-automation/setup.bat)** in the project root.
2. It automatically checks Python, installs/updates packages from `requirements.txt`, verifies **Tesseract OCR + Hindi (`hin`) language data**, verifies **Microsoft Word COM automation**, creates `input_petitions/`, and runs a smoke test.
3. Wait for `SETUP COMPLETE — READY TO USE`.

### Daily Usage (`run_petition.bat`)
1. Copy new petition PDFs into **`input_petitions/`** (see `PUT_PETITION_PDFS_HERE.txt` inside).
2. Double-click **[run_petition.bat](file:///c:/Users/Dell/Documents/GitHub/PETITION-automation/run_petition.bat)** — the menu shows the 3 default paths at the top, and you can press `Enter` on every prompt to use them automatically:
   - **`[1] Extract PDFs to Excel`**: Reads `input_petitions\` (or type `samples`), writes `output\excel_review\Master_Review_Upgraded.xlsx` (with `Letter_Date` set to today), and opens `output\excel_review` in File Explorer.
   - **`[2] Generate Letters from APPROVED Excel Rows`**: Reads `output\excel_review\Master_Review_Upgraded.xlsx`, generates 1-page `.docx` and `.pdf` letters into `output\runs\latest_letters\generated_letters\` for `APPROVED` rows only, and opens that folder in File Explorer.
   - **`[3] Generate Letters for APPROVED + READY Rows`**: Same as `[2]`, passing `--include-ready` to process both `APPROVED` and `READY` rows.
   - **`[4] Run Full Verification Tests`**: Runs `py -m unittest discover -v` across all unit and integration tests.

---

## Priority Order

```text
Accuracy first -> Exact template preservation second -> Automation third
```

No automation shortcut may compromise accuracy, role separation (`Insured` vs `Driver` vs `Claimant`), missing-value safety (never guessing absent/dotted fields), or 1-page typography.

---

## Repository Layout

```text
PETITION-automation/
+-- setup.bat                          <- One-click Windows dependency & environment setup
+-- run_petition.bat                   <- Interactive Windows launcher for Stage A, Stage B & tests
+-- requirements.txt                   <- Python package dependencies
+-- README.md                          <- Project overview & quick start
+-- CHANGELOG.md                       <- Release history (v0.1.0 -> v1.0.0)
+-- RULES.md                           <- Authoritative business rules (R1-R8)
+-- WORKFLOW.md                        <- Phase specifications & exit criteria
+-- TEMPLATE_FORMATTING.md             <- Word formatting & Kruti Dev 010 specifications
+-- DATA_SCHEMA.md                     <- PetitionRecord & Excel schema definitions
+-- EXTRACTION_SPEC.md                 <- OCR & structured legal parser specifications
+-- VALIDATION.md                      <- QA-01 to QA-10 acceptance checks
+-- AGENT_INSTRUCTIONS.md              <- Coding agent safety & implementation rules
|
+-- input_petitions/                   <- Drop folder for new incoming petition PDFs
+-- samples/                           <- Verified benchmark sample petition PDFs (read-only)
+-- templates/                         <- READ-ONLY original master Word templates
|   +-- master_template.doc            <- Original baseline master template (SHA-256 guarded)
|   +-- 134 C Letter - Insured Visit - Death Case.doc <- Updated BANGAR'S ASSOCIATE template
|   +-- master_template_manifest.json  <- Run-level placeholder map
|
+-- src/
|   +-- extractor/                     <- PDF loader, Tesseract OCR (hin+eng / pure hin), parser
|   +-- integration/                   <- PetitionRecord -> template field mapping & COM orchestrator
|   +-- production/                    <- CLI, two-stage Excel workflow, hash registry, review gates
|   +-- template_filler/               <- Surgical run-level .docx substitution & 1-page guard
|   +-- validator/                     <- QA-01..QA-10 & master template SHA-256 verification
|   +-- utils/                         <- Kruti Dev 010 converter, transliteration, get_page_count.ps1
|
+-- tests/
|   +-- unit/                          <- Unit & real-document regression tests
|   +-- integration/                   <- End-to-end Word COM & production workflow tests
|
+-- output/
|   +-- excel_review/                  <- Review workbooks & extracted JSONs
|   +-- pilot_single_run/              <- Accepted Pilot 1 reference artifacts
|   +-- runs/                          <- Timestamped Stage B letter outputs & audit logs
|   +-- test_phase2/                   <- Converted working master DOCX templates
|   +-- test_phase3/                   <- Verified Phase 3 extraction snapshots
|
+-- logs/
    +-- file_hash_registry.json        <- Persistent SHA-256 provenance registry
```

> **`templates/` is permanently read-only.** Original `.doc` templates are never opened with write access; SHA-256 baselines are verified before and after every Stage B run.

---

## Supported Insurers (23 Canonical Entities)

Insurer names and CC lines are populated dynamically from petition text (never hard-coded templates):
Cholamandalam MS, HDFC ERGO, TATA AIG, ICICI Lombard, Bajaj Allianz (`ctkt ,fy;kat TkUkjy ba’;ksjsal dEiuh fy-`), SBI General, Reliance General, New India Assurance, National Insurance, Oriental Insurance, United India, Go Digit, Zurich Kotak, Shriram General, IFFCO Tokio, Future Generali, Royal Sundaram, Magma HDI, Liberty General, Universal Sompo, Acko General, Navi General, and Raheja QBE.

---

## System Prerequisites

- Windows 10/11 with **Python 3.10+** (`python-docx`, `openpyxl`, `pymupdf`, `pytesseract`, `Pillow`, `pywin32`)
- **Tesseract OCR 5.x** with English (`eng`) and Hindi (`hin`) language packs on `PATH`
- **Microsoft Word** (Word COM automation for `.doc`/`.docx` export and exact 1-page PDF verification)
- **Kruti Dev 010** font installed on Windows for viewing/printing Hindi legal bodies in generated `.docx` letters

---

*Last updated: 2026-12-02 (v1.0.0)*
