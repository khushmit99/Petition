# RULES.md — Authoritative Business Rules

> These rules are **non-negotiable**. Every phase of development, every code change, and every
> generated document must comply. If a rule conflicts with a convenience shortcut, the rule wins.

---

## R1 — Template Integrity

| ID    | Rule |
|-------|------|
| R1-01 | There is ONE master template: `templates/master_template.doc`. It is the sole source of truth for letter structure, wording, and formatting. |
| R1-02 | Do not create separate insurer-specific template files. The insurer name and CC line are filled dynamically from petition data. |
| R1-03 | Do not redesign, recreate, or reformat the letter layout. |
| R1-04 | Preserve existing wording, paragraph order, fonts, spacing, alignment, margins, tabs, headers, footers, and page layout exactly. |
| R1-05 | Replace only the approved case-specific fields defined in DATA_SCHEMA.md and the field map in `templates/master_template_manifest.json`. |
| R1-06 | Yellow-highlighted fields in sample files are instructions only. Remove highlighting from final outputs; do not leave it in. |
| R1-07 | Never replace an entire Hindi paragraph or run just to change one field within it. Surgical run-level substitution is required. |
| R1-08 | Preserve original text encoding (Kruti Dev or Unicode) and all Word run-level formatting attributes. |
| R1-09 | Never open any file inside `templates/` with write access. All operations work on copies placed in `output/`. |
| R1-10 | The reference files (`chola_v2.doc`, `hdfc.doc`, `tata_aig.doc`) may be consulted for field variation context only. They are not used as templates and must not be filled or output. |

---

## R2 — Party Identification

| ID    | Rule |
|-------|------|
| R2-01 | The following roles must always be kept separate: Claimant, Injured Person, Vehicle Owner / Registered Owner, Insured Person, Driver, Insurance Company. |
| R2-02 | Never use the Claimant's name as a letter recipient unless the source explicitly identifies that person in the required recipient role. |
| R2-03 | Generate a letter for the vehicle owner/insured only when the petition or supplied source material explicitly identifies that person. |
| R2-04 | Generate a letter for the driver only when the petition or supplied source material explicitly identifies the driver. |
| R2-05 | Do not infer or combine roles (e.g., do not assume the registered owner is also the driver unless the petition states it). |
| R2-06 | Role identification must include a confidence score. Scores below the configured threshold must trigger a human-review flag, not automatic insertion. |

---

## R3 — Missing Information

| ID    | Rule |
|-------|------|
| R3-01 | Never guess any name, claim number, address, accident date, vehicle number, insurer, or branch. |
| R3-02 | If a field cannot be reliably identified, leave it blank in the generated letter. |
| R3-03 | Do not insert "Unknown", "N/A", "Not legible", "___", or any other explanatory placeholder into the letter body. |
| R3-04 | Record all uncertain or missing fields in an internal extraction report (log/JSON file), not in the letter itself. |
| R3-05 | Preserve leading zeros and exact alphanumeric identifiers (e.g., claim numbers, vehicle registration numbers). Do not truncate or reformat them. |

---

## R4 — Insurance Company and CC Line

| ID    | Rule |
|-------|------|
| R4-01 | Identify the insurance company solely from the petition text or explicitly supplied source material. |
| R4-02 | Populate the CC line using only the supported insurer name derived from the petition. |
| R4-03 | Do not invent branch names, addresses, or office details that are not present in the source. |
| R4-04 | The CC line must remain on the same page as its corresponding letter body. |
| R4-05 | Do not duplicate the CC line on a separate page. |
| R4-06 | The CC line is a dynamic field filled at runtime from the PetitionRecord. It is not hard-coded per template file. |

---

## R5 — Pagination

| ID    | Rule |
|-------|------|
| R5-01 | Each letter must fit entirely on one page. |
| R5-02 | The signature block and the CC line must appear on the same page as the letter body. |
| R5-03 | The next letter in a multi-letter document must begin on a fresh page (explicit page break). |
| R5-04 | Do not allow an extra page that contains only a repeated header, footer, signature, or CC line. |
| R5-05 | Pagination must be fixed through correct spacing and paragraph control, not by arbitrarily reducing all font sizes or redesigning the letter layout. |
| R5-06 | The system must render the output to PDF or page images and count pages programmatically; do not rely on subjective visual inspection alone. |

---

## R6 — Transliteration

| ID    | Rule |
|-------|------|
| R6-01 | Hindi names must be transliterated to English only for fields where the Word template expects English text. |
| R6-02 | Transliteration must produce a consistent, human-readable result for legal documents (prefer ISO 15919 or Hunterian conventions). |
| R6-03 | Transliteration output must be reviewed by a human before being treated as authoritative for any Party Name field. |
| R6-04 | Original Hindi text must always be preserved in the extraction report alongside the transliterated form. |

---

## R7 — Output Quality

| ID    | Rule |
|-------|------|
| R7-01 | Generated .docx files must open without errors in Microsoft Word 2007 or later. |
| R7-02 | Generated files must not contain corrupted characters, broken encoding artifacts, or garbled Hindi text. |
| R7-03 | Do not claim a feature works until it has been implemented and tested against a real or representative test case. |
| R7-04 | Every generated document must be logged with: input file name, output file name, fields populated, fields left blank, confidence scores, and page count. |

---

## R8 — Development Order

| ID    | Rule |
|-------|------|
| R8-01 | Follow the phase order in WORKFLOW.md exactly. Do not begin Phase N+1 before Phase N passes its exit criteria. |
| R8-02 | Do not write application code during Phase 1 (Documentation). |
| R8-03 | Do not modify Word templates during any phase. Inspection is permitted; modification is not. |
| R8-04 | Any deviation from the phase order requires explicit written approval from the project owner. |

---

## Change Log for This File

| Version | Date       | Change |
|---------|------------|--------|
| 1.0     | 2026-10-11 | Initial rules (Phase 1). Four separate insurer templates assumed. |
| 1.1     | 2026-10-11 | **Corrected (Phase 2):** Single master template architecture. R1-01, R1-02, R1-09, R1-10, R4-06 added/revised. Removed four-file requirement. |

---

*These rules supersede any conflicting instruction in code comments, commit messages, or informal notes.*

Last updated: 2026-10-11
