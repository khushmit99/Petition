# WORKFLOW.md — Development Phases and Exit Criteria

> All phases must be completed in order. Phase N+1 may not begin until Phase N has passed its
> exit criteria and received explicit approval. This sequencing is enforced by RULES.md R8.

---

## Phase 1 — Documentation

### Objective
Establish a complete, consistent, and accurate documentation baseline.

### Status: COMPLETE

### Exit Criteria Met
- All eight required documentation files created and internally consistent.
- No application code written.
- Missing inputs identified and communicated.

---

## Phase 2 — Word Template Stabilization

### Objective
Deeply understand the master template structure, field anchors, Kruti Dev Hindi encoding,
formatting, and pagination characteristics. Build a safe prototype that fills known test
values into a copy of the master template without corrupting it.

### Corrected Architecture (2026-10-11)
- **One master template**: `templates/master_template.doc` (source: `chola_v1.doc`).
- Reference examples: `chola_v2.doc`, `hdfc.doc`, `tata_aig.doc` — consulted for field
  variation understanding only; never used as fill targets.
- Dynamic fields (insurer name, CC line, recipient role) are filled at runtime from the
  PetitionRecord; no separate per-insurer template files exist.

### Entry Criteria
- Phase 1 exit criteria are fully met. [DONE]
- Project owner approval received. [DONE]
- At least one template file is available in `templates/`. [DONE — chola_v1.doc designated as master]

### Tasks
- [x] Locate all supplied .doc files (found in Downloads/).
- [x] Copy to `templates/` without modification; record baseline SHA256 hashes.
- [x] Confirm master template designation with project owner (chola_v1.doc selected).
- [x] Rename/copy master: `templates/master_template.doc`.
- [x] Inspect OLE2 binary structure of all files using olefile.
- [x] Determine encoding type: Kruti Dev confirmed.
- [x] Identify all dynamic fields and their locations in the master.
- [x] Record findings in TEMPLATE_FORMATTING.md.
- [x] Create `templates/master_template_manifest.json`.
- [x] Convert master_template.doc -> working .docx copy via Word COM (for python-docx inspection).
- [x] Complete run-level field mapping using python-docx on the .docx working copy.
- [x] Update TEMPLATE_FORMATTING.md with verified run-level findings.
- [x] Implement `src/template_filler/filler.py` prototype.
- [x] Write unit test with synthetic (non-petition) test data (`tests/unit/test_template_filler.py`).
- [x] Verify page count is exactly 1 per letter via Word COM.



### Exit Criteria
- Master template manifest is complete and verified.
- Template filler produces correct output using synthetic test values.
- Page count is exactly 1 per letter.
- Signature and CC line are on the same page as the letter body.
- No extra blank pages generated.
- No encoding corruption in Kruti Dev Hindi text.
- All dynamic fields substitute correctly including insurer name and CC line.
- Test results documented.

### Prohibited Actions During This Phase
- Starting PDF OCR or extraction (Phase 3).
- Modifying original template files.
- Creating per-insurer template files.

---

## Phase 3 — PDF Petition Extractor

### Objective
Build a pipeline that accepts a scanned Hindi petition PDF and produces a validated
PetitionRecord JSON with confidence scores.

### Entry Criteria
- Phase 2 exit criteria are fully met.
- At least one sample petition PDF is available in `samples/`.

### Tasks
- [x] Implement `src/extractor/` module (see EXTRACTION_SPEC.md for full spec).
- [x] Write unit tests for each extractor component (`tests/unit/test_extractor.py`).
- [x] Test against sample petition PDFs (`petition_copy_19.pdf`, `petition_copy_5_1.pdf`).
- [x] Validate output against DATA_SCHEMA.md.
- [x] Review transliteration output manually.

### Exit Criteria
- Extractor produces a valid PetitionRecord JSON for all test PDFs.
- Confidence scores are present for every extracted field.
- Roles are correctly identified without cross-contamination.
- No invented or guessed values appear in the output.

### Prohibited Actions During This Phase
- Connecting the extractor to the template filler (Phase 4).
- Modifying original template files.

---

## Phase 4 — Integration

### Objective
Connect the extractor to the template filler. Feed extracted PetitionRecord into the
master template filler and produce final .docx output files.

### Entry Criteria
- Phase 3 exit criteria are fully met.

### Tasks
- [ ] Implement orchestration layer:
  - Accept input PDF path.
  - Run extractor -> produce PetitionRecord.
  - Pass PetitionRecord fields (including insurer name and CC) to template filler.
  - Handle missing fields (leave blank per R3-02, log per R3-04).
  - Apply human-review flags for low-confidence fields.
  - Produce output .docx files.
- [ ] Integration tests: end-to-end PDF -> .docx for multiple insurer cases.

### Exit Criteria
- End-to-end pipeline runs without errors on all test PDFs.
- Output .docx files satisfy all RULES.md constraints.
- No guessed or invented values appear in any output.

---

## Phase 5 — Quality Assurance

### Objective
Systematically verify every generated document meets pagination, encoding, and
content accuracy standards.

### Entry Criteria
- Phase 4 exit criteria are fully met.

### Tasks
- [ ] Implement `src/validator/` module.
- [ ] Run full QA suite against all test outputs.
- [ ] Reject any document that fails validation; log the failure reason.

### Exit Criteria
- All generated .docx files pass the full validation suite.
- Zero extra pages in any letter.
- Zero encoding corruption detected.
- QA report generated and reviewed.
- Project owner signs off on final output quality.

---

## Change Control

Any request to skip a phase, merge phases, or change the phase order must be:
1. Raised explicitly by the project owner.
2. Assessed for impact on downstream phases.
3. Documented in CHANGELOG.md with a justification.

---

## Change Log for This File

| Version | Date       | Change |
|---------|------------|--------|
| 1.0     | 2026-10-11 | Initial workflow (Phase 1). Four separate templates assumed. |
| 1.1     | 2026-10-11 | **Corrected (Phase 2):** Single master template architecture. Phase 2 task list updated with completed and remaining tasks. chola_v1.doc designated as master. |

---

Last updated: 2026-10-11
