# CHANGELOG.md

All significant changes to the PETITION-automation project are recorded here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Dates are in ISO 8601 format (YYYY-MM-DD).

---

## [1.0.0] — 2026-12-02

### Production Release: Two-Stage Excel Workflow, BANGAR'S ASSOCIATE Format & One-Click Windows Setup
- **Two-Stage Excel-First Architecture (`src/production/excel_workflow.py`, `src/production/cli.py`)**:
  - Added `extract-to-excel` (Stage A) generating 28-column `Petitions_Master` and evidence-linked `Extraction_Audit` sheets across batch PDFs.
  - Added `generate-from-excel` (Stage B) treating `Petitions_Master` as the single source of truth, supporting separate `Generate_Insured_Letter` and `Generate_Driver_Letter` outputs, `--include-ready`, QA-01..QA-10 checks, and `Generation_Log`.
- **Today's Date Always Used for `Letter_Date` (`src/production/excel_workflow.py`, `src/integration/field_mapper.py`)**:
  - Stage A (`extract_to_excel`) and `map_record_to_template_data()` always populate `Letter_Date` with the current system date formatted as `DD-Mon-YYYY` instead of legacy court notice issue or filing dates.
  - Stage B (`generate_from_excel`) honors edited Excel `Letter_Date` values and defaults blank cells to today's date (`DD-Mon-YYYY`).
- **Upgraded Master Letter Format (`src/template_filler/filler.py`, `src/utils/kruti_dev.py`)**:
  - Integrated `BANGAR'S ASSOCIATE` 134(c) Notice format supporting dynamic `Injury` (`?kk;y`) vs `Death` (`ezr gksuk`) wording, distinct `Claimant` and `Injured/Deceased` Kruti Dev 010 names, `u-` placeholder replacement, yellow highlight stripping, and strict 1-page fit.
  - Fixed Kruti Dev 010 conjuncts, nukta glyphs (`ड़`/`ढ़`), reph+`ि` ordering (`र्` + `ि`), stray `\u094D` prevention, `प्रतापसिंह`, and Bajaj Allianz spelling (`ctkt ,fy;kat`).
- **Universal Multi-Pass OCR & Legal Parser Improvements (`src/extractor/parser.py`, `src/extractor/ocr_engine.py`, `src/extractor/pipeline.py`, `src/utils/transliteration.py`)**:
  - Added automatic pure-`hin` re-OCR fallback and `sanitize_hindi_party_name()` when embedded text or mixed OCR introduces Latin garbage (`SHR`, `ee SHIR`, `war`), plus OCR relation fixes (`पिंता`/`पित्ता` -> `पिता`).
  - Added Item 01/02 surname deduplication, full multi-line address extraction split cleanly into Line 1 + `District - <District> (<State>)`, corporate owner & cross-verified opponent parsing, Devanagari vehicle registration parsing (`CWI-823` -> `CW-1823`, `HR-67/D-2925`), Court Location priority rules, strict Devanagari word-boundary matching (`(?<![\u0900-\u097F])`), and 23 supported insurers.
- **Workspace Organization & Windows One-Click Tooling**:
  - Moved `get_page_count.ps1` to `src/utils/get_page_count.ps1`, removed legacy `scratch/` directory and temporary test runs/sheets, updated `.gitignore`, and enabled root `py -m unittest discover`.
  - Added `requirements.txt`, `setup.bat`, and interactive `run_petition.bat` with `input_petitions/` folder creation and File Explorer integration.

---

## [0.5.0] — 2026-10-11

### Phase 5: Controlled Production Readiness (Complete)
- **Validation Module (`src/validator/validator.py`)**:
  - Implemented `PetitionValidator` validating `PetitionRecord` schema, role separation (claimant never recipient), confidence scoring thresholds, and output quality checks QA-01 through QA-10.
  - Implemented automatic rejection of yellow instructional highlights (QA-04), template dummy placeholders (`Mr. Hare Singh`, `0000/2026`, etc., QA-05), and corrupted characters/tofu (QA-06).
  - Implemented automated master template baseline SHA-256 verification (QA-07).
- **Controlled Production Workflow (`src/production/workflow.py`)**:
  - Sequential single-threaded execution engine (strictly zero concurrency, no unattended processing).
  - Directory separation: `extracted_json/`, `generated_letters/`, `audit_logs/`, `rendered_pages/`.
  - Seven independent lifecycle stages with atomic per-stage checkpointing (`checkpoint.json`).
  - Supports non-destructive `--dry-run` mode (runs stages 1–3, extracts & validates data, skips letter generation).
- **Provenance & Duplicate Detection (`src/production/hash_registry.py`)**:
  - Persistent SHA-256 registry (`logs/file_hash_registry.json`) tracking inputs and preventing duplicate reprocessing without explicit override.
- **Human Review & Approval Safeguards (`src/production/review_manager.py`)**:
  - Scans for unresolved fields (missing owner/recipient, ambiguous vehicle registration, unresolved insurer branch/CC line, unassigned case number, low-confidence fields).
  - Presents field, value, reason, source page citation, and evidence snippet for human review.
  - Requires explicit decision callback (`APPROVED_LEAVE_BLANK`, `APPROVED_AS_IS`, `USER_CORRECTED`, `REJECTED`) before letter generation; blocks generation if review is pending.
- **Controlled Pilot CLI (`src/production/cli.py`)**:
  - Command-line runner supporting explicit file selection (`--files`), controlled pilot (`--pilot`), dry runs (`--dry-run`), review modes (`--interactive`, `--auto-review-blank`), and caching (`--cache-dir`).
- **Pilot Single Petition Execution & Name Accuracy Audit (`samples/petition_copy_19.pdf`)**:
  - Re-examined 300 DPI high-resolution scans of Page 1 and Page 4.
  - Verified Respondent 01 (Driver): Original scan reads `01) दरियावसिंह पिता हटु डामोर`. Resolved OCR token misreading (`ee SHIR` -> `हटु डामोर`), transliterating to `Dariyavsingh S/o Hatu Damor`.
  - Verified Respondent 02 (Vehicle Owner): Explicitly designated as vehicle owner on Page 4 para 21(b) (`विपक्षी क्रमांक 02 उक्त वाहन का स्वामी`). Resolved OCR token misreading (`SHR` -> `डामोर`), transliterating to `Narsingh S/o Govardhan Damor`.
  - Extracted residence: `Gram Buchadungri, Tahsil Ranapur`, `District - Jhabua M.P.`.
  - Re-generated DOCX/PDF letters: strictly 1 page, zero highlights, pristine typography.
  - Master template SHA-256 and sample PDF hashes verified bit-for-bit untouched.
- **Comprehensive Test Coverage**:
  - 15 unit tests passing (`tests/unit/`).
  - 10 integration tests passing (`tests/integration/`).
  - Pilot execution across all 3 sample petitions verified with 100% acceptance and 1-page constraints.
  - Master template SHA-256 and all sample PDF hashes confirmed untouched.

---

## [0.4.0] — 2026-10-11

### Phase 4: Integration (Complete)
- **Field Mapping Architecture**: Implemented `src/integration/field_mapper.py` defining explicit, strict mapping between `PetitionRecord` schema and `MasterTemplateFiller` run-level parameters.
  - Role separation: claimant is never recipient; vehicle owner is recipient if identified; driver is kept separate.
  - Strict missing-data enforcement: unassigned case number, placeholder dots for owner/driver, ambiguous vehicle registrations, or disputed insurer branches are cleanly left blank in letter body without dummy placeholders or guessing.
  - Unicode to Kruti Dev 010 translation: built `src/utils/kruti_dev.py` for injured person and party name conversion into legacy Kruti Dev font runs.
- **Integration Orchestrator**: Built `src/integration/orchestrator.py` bridging extractor output to Word template generation. Automates Word COM pagination verification and PyMuPDF PDF rendering.
- **Template Filler Enhancements**: Updated `MasterTemplateFiller` to safely replace unresolved fields with empty strings and strip yellow highlight instructions, preserving document structure.
- **Automated Verification**: Implemented `tests/integration/test_phase4_integration.py` (6 tests passing in 14.5s):
  - Synthetic record with full field population -> 1 page confirmed via Word COM & PDF.
  - Synthetic record with missing fields -> blank fields verified, zero dummy placeholders remaining.
  - `petition_copy_19.pdf` -> 1 page confirmed, owner Narsingh S/o Govardhan, registration MP-45-ZK-7118, Bajaj Allianz.
  - `petition_copy_5_1.pdf` -> 1 page confirmed, recipient blank (owner dots in petition), registration MP-09-PA-0842.
  - `23362_petition.pdf` -> 1 page confirmed, vehicle registration left blank (conflicting raw OCR candidates preserved in log), CC line left blank (Indore vs Bhopal branch discrepancy preserved in log), case number left blank (not assigned on filing).
  - Source template `templates/master_template.doc` SHA-256 integrity verified bit-for-bit identical.
- **All Unit & Integration Tests Passing**: 10/10 tests green (4 unit tests, 6 integration tests). Master template and prior sample outputs untouched.

### Phase 3.1: Targeted Verification Before Integration (`23362_petition.pdf`)
- **Vehicle Registration Verification**:
  - Re-examined original scanned pages 4, 6, and 7 directly from image rasters at 300 DPI.
  - Performed pixel stroke measurement across all 4 occurrences: proved glyphs between `MP` and `NH` have 21–25px width and vertical seriffed stems (digit `11`), contrasting with 45px wide closed-crossbar digits (`4`).
  - Removed arbitrary RTO code replacement heuristics from `parser.py`.
  - Preserved raw OCR candidates (`MP 44NH9244` on p. 4, `MP 4 NH 9244` on p. 6, `MP 44 NH 9244` on p. 7) and marked vehicle registration for human review (`review_flag: True`) due to whole-page OCR variance.
- **Insurer Name & Branch Verification**:
  - Verified exact Hindi source text on Page 2 (`चौलामण्डलम ... जनरल इंश्योरेन्स कम्पनी लिमिटेड`) and Page 5 (`चौलामण्डलम एम.एस. जनरल इंश्यो. कंपनी लिमिटेड`).
  - Kept source wording separate from canonical normalized legal name (`Cholamandalam MS General Insurance Company Limited`).
  - Audited branch details: identified two distinct addresses in the petition (Indore office on Page 2 vs. Bhopal office on Page 5); avoided inventing branch details and flagged for human review (`review_flag: True`).
- **Regression Checks**:
  - All 4 unit tests passing (`Ran 4 tests in 36.750s OK`).
  - Master template `templates/master_template.doc` verified intact (`D16F9F626B2E970A5ABAE1973986B94DBA056E27F04393A7B4304D8C80782620`).
  - All 3 sample PDFs and prior sample JSON records verified intact. Data schema unchanged. No letter generation or integration started.

### Phase 3 Additional Test: `23362_petition.pdf`
- **Source Preservation**: Ingested and verified `samples/23362_petition.pdf` from `Downloads/23362 - PETITION.pdf` with matching SHA-256 (`94BAFE2A7C513299671D2AE77CD0F5E5B61BDDCE7651CAAFC50EC864D4851B5D`).
- **OCR Preprocessing Robustness**: Adapted `preprocess_image` in `ocr_engine.py` to prevent contrast/sharpening distortion on Devanagari Hindi scans, capturing clean text across all 8 pages.
- **Transliteration & Legal Parser Generalization**: Updated `transliteration.py` with phonetic anusvara rules and dictionary support; updated `parser.py` to separate court notice date (`09/10/2026`), notice issue date (`24/09/2026`), accident date (`27/03/2026`), and filing date (`25/09/2026`).
- **Insurer & Vehicle Recognition**: Added Cholamandalam MS keywords to lookup table; recognized vehicle registration `MP-11-NH-9244`.
- **Adherence to No-Guessing Policy**: Preserved blank case number (`None`) and unstated crime number (`None`) with strict review flags.
- **Verification**: Verified 100% pass on all 4 unit tests in `tests/unit/test_extractor.py` and `tests/unit/test_template_filler.py`. Prior sample outputs and master template remain untouched.


### Phase 3: PDF Petition Extractor (Complete)
- **Source File Ingestion & Verification**: Verified and copied two sample petition PDFs (`PETITION COPY (19).pdf` and `petition copy (5) (1).pdf`) from `Downloads` to `samples/` with identical SHA-256 hashes recorded.
- **PDF Loader**: Built `src/extractor/pdf_loader.py` supporting dual-mode ingestion (embedded text layer extraction + 300 DPI high-resolution page rendering).
- **OCR Engine**: Built `src/extractor/ocr_engine.py` using Tesseract 5.x (`hin+eng`) with image enhancement (contrast boost & sharpening) and automatic page segmentation.
- **Transliteration**: Implemented `src/utils/transliteration.py` with phonetic Devanagari-to-English legal name transliteration (ISO 15919 / Hunterian conventions).
- **Structured Legal Parser**: Implemented `src/extractor/parser.py` extracting case details, court location, vehicle details, accident details, and distinct party roles (claimant, injured person, driver, vehicle owner, insurer) with source evidence and confidence scores.
- **Strict No-Guessing Enforcement**: Placeholder dots and absent values in petition text are preserved as `null` without guessing (e.g. driver/owner dots in petition 5_1).
- **Pipeline & Reporting**: Implemented `src/extractor/pipeline.py` emitting `PetitionRecord` JSON and detailed Markdown diagnostic reports.
- **Test Suite**: Implemented `tests/unit/test_extractor.py`; both tests passing (`OK`).


---

## [0.2.0] — 2026-10-11

### Phase 2: Word Template Stabilization (Complete)
- **Architecture Correction**: Replaced 4-template requirement with single master template architecture per project owner direction.
- **Template Discovery & Baseline**: Found 4 legacy `.doc` files in `Downloads/`; copied into `templates/` untouched; recorded baseline SHA256 integrity hashes.
- **Master Template Designation**: User explicitly designated `chola_v1.doc` as the master template (`templates/master_template.doc`). Other 3 files designated as field-variation reference documents.
- **Encoding Verification**: Verified Hindi encoding is Kruti Dev ASCII (`Kruti Dev 010` font at 14.0 pt), not Unicode Devanagari.
- **Working Copy Conversion**: Converted `master_template.doc` to `.docx` working copy via Microsoft Word COM (2007) without altering original `.doc`.
- **Run-Level Mapping**: Completed deep run-level mapping of all 16 dynamic field occurrences across paragraphs in [master_template_manifest.json](file:///c:/Users/Dell/Documents/GitHub/PETITION-automation/templates/master_template_manifest.json).
- **Multi-Run Placeholders**: Identified multi-run tokenized fields (dates, multi-word English/Hindi entities) and implemented collapse substitution strategy.
- **Template Filler Prototype**: Implemented [MasterTemplateFiller](file:///c:/Users/Dell/Documents/GitHub/PETITION-automation/src/template_filler/filler.py) in `src/template_filler/filler.py` operating strictly on runs.
- **Unit Testing**: Implemented [test_template_filler.py](file:///c:/Users/Dell/Documents/GitHub/PETITION-automation/tests/unit/test_template_filler.py); all tests passed with synthetic test data.
- **Pagination Verification**: Verified with Word COM that generated document output has an exact page count of 1 with signature and CC line on the same page.
- **Documentation Alignment**: Synchronized `README.md`, `RULES.md`, `WORKFLOW.md`, `TEMPLATE_FORMATTING.md`, `AGENT_INSTRUCTIONS.md`, and `templates/master_template_manifest.json`.



---

## [0.1.0] — 2026-10-11

### Phase 1: Documentation (Initial)

#### Added
- `README.md` — Project overview, architecture diagram, repository layout, phase status table.
- `RULES.md` — Eight rule categories (R1-R8) covering template integrity, party identification, missing information, insurance/CC, pagination, transliteration, output quality, and development order.
- `WORKFLOW.md` — Five development phases with entry criteria, task lists, exit criteria, and prohibited actions per phase.
- `TEMPLATE_FORMATTING.md` — Word template read-only policy, Hindi encoding detection (Kruti Dev vs. Unicode), run-level substitution rules, highlight removal, paragraph/layout preservation, and pagination requirements.
- `DATA_SCHEMA.md` — Full PetitionRecord schema v1.0 with all party roles (claimant, injured person, vehicle owner, insured person, driver, insurance company), case fields, vehicle fields, accident fields, and extraction report structure.
- `EXTRACTION_SPEC.md` — Eight-step extraction pipeline specification, confidence scoring thresholds, known challenges and mitigations, insurer name lookup table, and inputs required before Phase 3.
- `VALIDATION.md` — Phase-by-phase validation checks (TF-01 to TF-08, EXT-01 to EXT-08, INT-01 to INT-05, QA-01 to QA-10), project-level acceptance criteria, regression testing policy, and human review workflow.
- `AGENT_INSTRUCTIONS.md` — Mandatory pre-work checklist, file safety rules, run-level substitution code patterns, extraction rules with code examples, pagination guard, logging requirements, commit discipline, hard failure definitions, and phase gate questions.
- `CHANGELOG.md` — This file.

#### Status
- Repository was empty at start of Phase 1.
- No application code written.
- No template files available yet (needed for Phase 2).
- No sample petition PDFs available yet (needed for Phase 3).

#### Missing Inputs Identified
- Word template files (chola.docx, hdfc.docx, tata_aig.docx, icici_lombard.docx) must be placed in `templates/` before Phase 2 can begin.
- At least one sample petition PDF must be placed in `samples/` before Phase 3 can begin.

---

*Entries above this line are historical. New entries go at the top of the [Unreleased] section.*
