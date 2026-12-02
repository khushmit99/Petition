# AGENT_INSTRUCTIONS.md — Instructions for Future Coding Agents

> Read this file **before** taking any action on this repository. These instructions govern
> how automated coding agents must behave when working on PETITION-automation. Violating these
> rules may corrupt legal documents or introduce incorrect information into real petition letters.

---

## 0. Before You Do Anything

1. Read RULES.md in its entirety. Every rule in that file is non-negotiable.
2. Read WORKFLOW.md and identify which phase is currently active.
3. Only perform tasks that are within the scope of the currently active phase.
4. If you are unsure which phase is active, stop and ask.

---

## 1. File Safety

| DO | DO NOT |
|----|--------|
| Open template files in read-only mode for inspection. | Open template files with write access. |
| Work on copies of templates placed in `output/`. | Modify, overwrite, or delete any file in `templates/`. |
| Create new files in `src/`, `tests/`, `output/`, `logs/`. | Delete or reorganize existing files without explicit approval. |
| Inspect existing files before modifying them. | Overwrite existing documentation without first reading it. |
| Append to CHANGELOG.md when making significant changes. | Create duplicate documentation files. |

---

## 2. Template Filling — Critical Rules

These rules apply to any code that touches Word (.docx) files.

### 2.1 Copy Before Modifying
```python
# ALWAYS do this before any substitution
# Master template is converted to .docx working copy via Word COM:
# win32com.client Word SaveAs(..., 12) -> output/<case_ref>.docx
doc = Document("output/working_copy.docx")
# Work on doc copy, NEVER on files in templates/

```

### 2.2 Run-Level Substitution Only
- Never use `paragraph.text = ...` — this destroys all run formatting.
- Never use `paragraph.clear()` — this removes all runs.
- Only modify `run.text` for the specific run(s) identified as placeholders.
- Preserve all other `run.*` attributes: bold, italic, underline, font, size, color, highlight.

### 2.3 Highlight Removal
After substituting a run''s text, remove the yellow highlight:
```python
from docx.oxml.ns import qn
from lxml import etree

# Remove highlight element from run XML
rPr = run._r.get_or_add_rPr()
highlight = rPr.find(qn("w:highlight"))
if highlight is not None:
    rPr.remove(highlight)
```

### 2.4 Encoding Preservation
Before substituting, check the run''s font:
```python
font_name = run.font.name or run.style.font.name
if "Kruti" in (font_name or ""):
    # Text must be Kruti Dev encoded before insertion
    replacement = convert_unicode_to_kruti_dev(replacement)
```

### 2.5 Never Leave Blank Placeholder Text
If a field is null/blank, set the run''s text to an empty string:
```python
run.text = ""  # Correct: blank
run.text = "Unknown"  # WRONG: violates R3-03
run.text = "N/A"      # WRONG: violates R3-03
```

---

## 3. Extraction — Critical Rules

### 3.1 No Invented Values
```python
# WRONG - do not do this
if not found_name:
    return "Unknown Person"

# CORRECT
if not found_name:
    return None  # Returns null in JSON; blank in letter
```

### 3.2 Confidence Threshold Enforcement
```python
CONFIDENCE_THRESHOLD = 0.80

def should_use_field(value, confidence):
    if confidence < CONFIDENCE_THRESHOLD:
        # Do not populate the letter; flag for review
        return None, True   # value=None, review_flag=True
    return value, False
```

### 3.3 Role Isolation
Never copy a value from one role to another:
```python
# WRONG
if vehicle_owner_name is None:
    vehicle_owner_name = claimant_name  # Violates R2-05

# CORRECT
vehicle_owner_name = None  # Leave blank; log in extraction report
```

### 3.4 Preserve Exact Identifiers
```python
# WRONG
claim_number = claim_number.lstrip("0")  # Destroys leading zeros

# CORRECT
claim_number = raw_claim_number  # Keep exactly as found
```

---

## 4. Pagination — Critical Rules

### 4.1 Always Validate Page Count
After generating any .docx, run the page count check:
```python
def validate_page_count(docx_path, expected_pages):
    # Convert to PDF using LibreOffice or docx2pdf
    pdf_path = convert_to_pdf(docx_path)
    # Count pages
    page_count = count_pdf_pages(pdf_path)
    if page_count != expected_pages:
        raise PaginationError(f"Expected {expected_pages} pages, got {page_count}")
```

### 4.2 If Overflow Occurs
1. Log the event.
2. Try reducing non-essential whitespace (paragraph spacing) — only if safe to do so.
3. If still overflowing: flag for human review. Do NOT reduce font sizes.
4. Do NOT mark the document as validated if it overflows.

---

## 5. Logging Requirements

Every pipeline run must produce:
- A `PetitionRecord` JSON file in `logs/<case_ref>_record.json`.
- A human-readable extraction report in `logs/<case_ref>_report.md`.
- A validation log in `logs/<case_ref>_validation.log`.

The log must record:
- Input file name and path.
- All extracted fields and their values.
- All null/blank fields and the reason.
- Confidence scores for every field.
- Human-review flags.
- Page count of each generated letter.
- Pass/fail result for each validation check.

---

## 6. Commit and Change Discipline

- Do not commit generated output files (.docx, .pdf, .png) to the repository.
- Do not commit template files with modifications — they should never change.
- Append to CHANGELOG.md for every significant code change.
- Every commit message must reference the phase and task (e.g., "Phase 2: implement run-level substitution for Chola template").

---

## 7. What Counts as a Coding Agent Error

The following are hard failures that must be fixed before any output is accepted:
- Any letter containing "Unknown", "N/A", "Not legible", or similar placeholders.
- Any letter where the claimant''s name was used in a role not supported by source evidence.
- Any letter with page count != 1.
- Any extra blank page in the output.
- Any garbled or corrupted Hindi text.
- Any modified original template file.
- Any invented vehicle registration number, claim number, or insurer name.
- Any missing or incorrect CC line.
- Any yellow highlighting remaining in the output.

---

## 8. Phase Gate Check

Before beginning any task, answer these questions:

1. Which phase is currently active? (Check WORKFLOW.md.)
2. Is this task within scope for that phase? (If not, stop.)
3. Have all entry criteria for this phase been met? (If not, raise the issue.)
4. Have all exit criteria for the previous phase been met and approved? (If not, stop.)

If you cannot answer all four questions confidently, stop and ask for clarification.

---

## 9. Quick Reference — Prohibited Actions by Phase

| Phase | Prohibited Actions |
|-------|--------------------|
| 1     | Writing any application code. Modifying templates. Running OCR. |
| 2     | Modifying original templates. Starting OCR implementation. |
| 3     | Connecting extractor to template filler. Modifying templates. |
| 4     | Skipping validation. Releasing unvalidated output. |
| 5     | Marking a document as validated without running all QA checks. |
| Any   | Deleting or overwriting files without explicit approval. Inventing field values. Reducing font sizes to fix pagination. |

---

Last updated: 2026-10-11
