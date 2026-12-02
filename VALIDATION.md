# VALIDATION.md — Testing, Quality Checks, and Acceptance Criteria

> This document defines what "done and correct" means for every phase. No output may be declared
> complete unless it passes all applicable checks listed here.

---

## 1. Validation Philosophy

- **Never claim something works until it has been tested.**
- Tests must use real or representative inputs, not toy examples that bypass edge cases.
- Every test must have a documented expected output that was produced by a known-good reference
  (human-reviewed letter or original template).
- Automated checks complement — but do not replace — human review for high-stakes outputs.

---

## 2. Phase 2 Validation: Template Filling

### 2.1 Unit Tests

Each test uses hard-coded field values (no OCR). For each template:

| Test ID  | Description | Pass Condition |
|----------|-------------|----------------|
| TF-01    | Fill all required fields with valid English values. | Output file opens in Word without errors. All placeholder text replaced. No yellow highlighting in output. |
| TF-02    | Fill with a field that contains a long value (name > 50 characters). | Letter still fits on one page. No text overflow. |
| TF-03    | Leave all optional fields blank. | No placeholder text visible in output. No "Unknown" or "N/A" inserted. |
| TF-04    | Fill with Hindi Unicode text in applicable fields. | Hindi text renders correctly in Word. No garbled characters. |
| TF-05    | Fill a template that uses Kruti Dev encoding. | Kruti Dev runs retain Kruti Dev encoding after substitution. |
| TF-06    | Fill all fields to maximum expected length simultaneously. | Letter still fits on one page. Signature and CC on same page. |
| TF-07    | Generate a two-letter document (two insurers). | Letter 1 on page 1, Letter 2 on page 2. No extra pages. |
| TF-08    | Original template file is unchanged after filling. | MD5/SHA256 hash of original template file matches pre-test hash. |

### 2.2 Page Count Check (Mandatory)
- Render each output .docx to PDF using LibreOffice headless or python-docx2pdf.
- Count pages using PyPDF2 or pdfplumber.
- A single letter must be exactly 1 page.
- Any deviation triggers an automatic FAIL.

### 2.3 Encoding Integrity Check
- Open the output .docx with python-docx.
- For each run that was modified, verify that `run.font.name` matches the original template run''s font name.
- Verify that no replacement text contains question marks (?) or replacement characters (U+FFFD) in positions where they were not present in the input value.

---

## 3. Phase 3 Validation: Extraction

### 3.1 Ground Truth Fixtures
For each sample petition PDF in `tests/fixtures/`:
- A manually produced `expected_record.json` must exist conforming to DATA_SCHEMA.md.
- The expected record must be reviewed and approved by a human with Hindi reading ability before use.

### 3.2 Extraction Tests

| Test ID  | Description | Pass Condition |
|----------|-------------|----------------|
| EXT-01   | Extract claimant name from a clear Hindi petition. | Extracted name matches expected within acceptable transliteration variation. Confidence >= 0.85. |
| EXT-02   | Extract vehicle registration number. | Extracted number matches expected exactly (character-for-character, including leading zeros). |
| EXT-03   | Extract insurance company name. | Mapped to the correct template_slug. |
| EXT-04   | Petition where claimant != injured person. | Both roles populated with correct, distinct names. No cross-contamination. |
| EXT-05   | Petition where driver is not mentioned. | driver fields are null. No name is invented. |
| EXT-06   | Petition with low-quality scan. | Extractor does not crash. Fields with low OCR confidence have review_flag = true. |
| EXT-07   | Petition with a partial date (only year visible). | Date field contains partial value; field is flagged for review. |
| EXT-08   | Claim number with leading zeros. | Leading zeros preserved exactly. |

### 3.3 Extraction Accuracy Metrics
Measured over the full test fixture set:

| Metric | Minimum Acceptable |
|--------|--------------------|
| Field-level precision | >= 0.90 for high-priority fields (names, registration number, claim number). |
| Field-level recall | >= 0.85 for high-priority fields. |
| Role identification accuracy | >= 0.95 (correct role assigned to correct person). |
| False "invented" values | 0 (zero tolerance). |
| Confidence calibration | Predicted confidence >= 0.80 should correspond to >= 90% actual accuracy. |

---

## 4. Phase 4 Validation: Integration

### 4.1 End-to-End Tests

| Test ID  | Description | Pass Condition |
|----------|-------------|----------------|
| INT-01   | Run full pipeline on a clean petition PDF with all fields present. | Output .docx passes all Phase 2 and Phase 3 checks. No manual intervention needed. |
| INT-02   | Run on a petition where the driver is not named. | Driver letter is not generated. No driver information appears in any letter. |
| INT-03   | Run on a petition with low-confidence fields. | Low-confidence fields are blank in the letter. Extraction report flags them. |
| INT-04   | Run on a petition for an insurer not in the template registry. | System fails gracefully with a clear error message. No partial output generated. |
| INT-05   | Run on a corrupt/unreadable PDF. | System fails gracefully. No partial output generated. Error logged. |

---

## 5. Phase 5 Validation: Quality Assurance

### 5.1 Full QA Checklist (Per Document)

| Check ID | Description | Method |
|----------|-------------|--------|
| QA-01    | Page count = 1 per letter. | Automated: render to PDF, count pages. |
| QA-02    | Signature and CC on same page as letter body. | Automated: verify no page break between body and signature. |
| QA-03    | No extra blank page at end of document. | Automated: render and count. |
| QA-04    | No yellow highlighting in output. | Automated: inspect run highlight attributes. |
| QA-05    | No placeholder text remaining in output. | Automated: search for known placeholder strings. |
| QA-06    | No garbled Hindi characters. | Automated: check for U+FFFD; manual spot-check. |
| QA-07    | Original template file unchanged. | Automated: hash comparison. |
| QA-08    | All populated fields match extraction report values. | Automated: cross-check JSON vs. DOCX content. |
| QA-09    | Fields marked as null in extraction report are blank in letter. | Automated. |
| QA-10    | Low-confidence fields produce human-review flag, not auto-filled output. | Automated: check review_flag in report. |

### 5.2 Acceptance Criteria (Project-Level)

The project is considered ready for production use when:
- [ ] All Phase 2 tests pass for all four templates.
- [ ] All Phase 3 tests pass for all available fixture PDFs.
- [ ] All Phase 4 end-to-end tests pass.
- [ ] All QA checks pass for all test outputs.
- [ ] Zero invented values have been observed in any test run.
- [ ] A human reviewer (with Hindi reading ability) has approved at least three sample outputs per template.
- [ ] The project owner has formally signed off.

---

## 6. Regression Testing

- Every bug fix must be accompanied by a new test that would have caught the bug before the fix.
- The full test suite must be run and must pass before any code is merged.
- Test results must be logged with: date, version, pass/fail count, and any new failures introduced.

---

## 7. Human Review Workflow

For outputs flagged with `review_required = true`:
1. The system generates the letter with flagged fields left blank.
2. The extraction report is presented to the human reviewer alongside the generated letter.
3. The human reviewer fills in or approves the blank fields.
4. The system re-renders the letter with human-approved values.
5. The human reviewer gives final approval.
6. The final approved letter is logged with the reviewer''s name and timestamp.

---

Last updated: 2026-10-11
