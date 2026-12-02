# TEMPLATE_FORMATTING.md — Word Template Preservation, Hindi Encoding, and Pagination

> This document governs how the master Word template must be treated during Phase 2 and all
> subsequent phases. No implementation may contradict these requirements.
> Section 8 is now populated with verified Phase 2 inspection findings.

---

## 1. Guiding Principle

The master template (`templates/master_template.doc`) is the authoritative source of truth
for letter content, structure, and appearance. The system's job is to fill in approved
dynamic fields — not to redesign the letter.

**Any change that is not an approved field substitution is a violation of template integrity.**

There is only one master template. Insurer name and CC line are dynamic fields within it.

---

## 2. Template File Handling

### 2.1 Read-Only Originals
- All files in `templates/` are treated as permanently read-only.
- No code may open any file in `templates/` with write access.
- Before any field substitution, the master template must be:
  1. Copied to a working `.doc` path in `output/`.
  2. Converted to `.docx` using Word COM (`SaveAs` with `wdFormatXMLDocument = 12`).
  3. The `.docx` copy is then opened with python-docx for run-level substitution.
- The originals in `templates/` are never modified.

### 2.2 Copy/Conversion Naming Convention
```
output/<case_ref>_<YYYYMMDD>.docx
```
Example: `output/MV123_20261011.docx`

### 2.3 Reference-Only Files
The following files in `templates/` are reference examples only:
- `chola_v2.doc` — Two-letter structure (Insured + Driver). Consult for driver-letter wording.
- `hdfc.doc` — HDFC Ergo CC line format. Consult for HDFC insurer name formatting.
- `tata_aig.doc` — Driver/death case wording. Consult for death-case variant phrasing.

These files must not be filled, output, or opened with write access.

---

## 3. Dynamic Fields Map

The following fields change per case and per recipient. All other content in the template
is static and must not be touched.

| Field ID (DATA_SCHEMA.md) | Location in Template | Language | Notes |
|---------------------------|----------------------|----------|-------|
| recipient.name_english | Recipient address block, line 1 | English | "Mr./Mrs. <Name> S/o <Father>" |
| recipient.role_label | Recipient address block, line 1 (suffix) | English | "(Insured)", "(Driver)", "(Owner)" — from chola_v2 reference |
| recipient.address_line1 | Recipient address block, line 2 | English | |
| recipient.address_line2 | Recipient address block, line 3 | English | |
| letter.date | Same line as recipient address block (right-aligned) | English | Format: DD-Mon-YYYY (e.g., 02-Jun-2026) |
| vehicle.registration_number | Subject line (Hindi body) and Hindi body paragraph | Kruti Dev encoded | Embedded in Kruti Dev text |
| accident.date | Hindi body paragraph | Kruti Dev encoded | Embedded in Kruti Dev text — format as found |
| injured_person.name_english | Hindi body paragraph | Kruti Dev encoded | Name embedded in Kruti Dev sentence |
| claimant.name_english | Hindi body paragraph (with "(Claimant)" label) | Kruti Dev encoded | From chola_v2 reference |
| case.case_number | Hindi body paragraph | Kruti Dev encoded | e.g., "0000/2026" |
| insurance_company.name | CC line + Hindi body opening | English + Kruti Dev | CC line is plain English; body reference is Kruti Dev |
| court_location | Subject line / court location field | English | e.g., "Indore(MADHYA PRADESH)" |
| case.claim_number | CLAIM NO. field | English | Preserve leading zeros |

---

## 4. Hindi Encoding — CONFIRMED FINDINGS (Phase 2)

### 4.1 Encoding Type: Kruti Dev (NOT Unicode Devanagari)

All four supplied .doc files use **Kruti Dev ASCII-encoding** for Hindi text.

What this means:
- Hindi text appears as ordinary ASCII characters (range 0x20–0x7E) in the binary file.
- The characters look like Latin letters in raw hex but render as Devanagari glyphs when
  the Kruti Dev font is applied.
- For example: "egksn;]" in ASCII = "महोदय," in Kruti Dev rendering.
- This is NOT Unicode Devanagari (U+0900–U+097F).

Evidence from binary inspection:
- OLE2 FIB magic: 0xA5EC (Word 97-2003 binary format) for all four files.
- nFib = 193 for all four files (Word 97 format version indicator).
- The devanagari_chars extracted by scanning for U+0900–U+097F code points were spurious
  OLE2 structural bytes, NOT real Hindi text. The actual Hindi content is in the ASCII-range
  bytes rendered via Kruti Dev font.
- All meaningful Hindi content appeared in the ascii_runs extraction as Kruti Dev-encoded
  strings (e.g., "egksn;]", "pksykeaMye ,e ,l TkUkjy", "nq?kZVuk fnukad").

### 4.2 Encoding Preservation Rules
- Do not convert any Kruti Dev text to Unicode Devanagari during substitution.
- If a dynamic field value arrives as Unicode Devanagari (e.g., from OCR), it must be
  converted to Kruti Dev encoding before insertion into a Kruti Dev run.
- Use a verified Kruti Dev <-> Unicode lookup table or library.
- Do not change the font name of any Kruti Dev run.
- Do not alter any run that contains Kruti Dev-encoded Hindi unless it is explicitly in
  the dynamic fields list in Section 3.

### 4.3 Font Identification (to be confirmed on .docx working copy)
Expected font name for Kruti Dev runs: "Kruti Dev 010" or similar.
Must be confirmed with python-docx after Word COM conversion in Phase 2.

### 4.4 English Text Encoding
Recipient name, date, "BY REGISTERED AD POST ONLY", "WITHOUT PREJUDICE", CC line, and
the footer address block use standard English characters with standard fonts (Times New Roman
or similar). These fields do not require Kruti Dev encoding.

### 4.5 Mixed Document Structure
Each letter is a mixed document:
- English header block (recipient, date, subject line labels in English).
- Kruti Dev body paragraphs (the Hindi letter body).
- English footer/CC line.
- English letterhead (BANGAR ASSOCIATE header, address, phone).

---

## 5. Run-Level Substitution

### 5.1 What Run-Level Means
In python-docx, each `Paragraph` contains multiple `Run` objects. Each Run has its own
formatting (bold, italic, font, size, color, highlight). A single field value may span
one or more runs.

Run-level substitution means:
- Locate the exact run(s) containing the placeholder text.
- Replace only the `run.text` value.
- Leave all other properties of the run unchanged: `run.bold`, `run.italic`, `run.font.name`,
  `run.font.size`, `run.font.color`, `run.underline`, etc.
- Do not merge runs, split runs, or reformat adjacent runs.

### 5.2 Multi-Run Placeholders
If a placeholder is split across multiple runs:
1. Concatenate the text of all involved runs to confirm the full placeholder.
2. Place the replacement text in the first run of the group.
3. Clear the text of all subsequent runs in the group (set to empty string "").
4. Preserve all formatting of the first run.

### 5.3 Highlight Removal
After substituting a run, remove any yellow highlight attribute:
```python
from docx.oxml.ns import qn
rPr = run._r.get_or_add_rPr()
highlight = rPr.find(qn("w:highlight"))
if highlight is not None:
    rPr.remove(highlight)
```
Note: Binary inspection found zero highlight markers (sprmCHighlight) in all four .doc files.
Highlight may be applied differently in the .docx working copy; verify after conversion.

### 5.4 Kruti Dev Substitution in Body Paragraphs
For dynamic fields embedded inside Kruti Dev-encoded Hindi paragraphs (vehicle number,
accident date, names, case number):
- The template contains example values (e.g., "MP-11-NH-0507", "31/01/2026").
- Substitution replaces exactly these example strings within the Kruti Dev run.
- The surrounding Kruti Dev sentence structure must not be altered.
- Replacement values must match the encoding of the surrounding run.

---

## 6. Paragraph and Layout Preservation

### 6.1 What Must Not Change
- Paragraph style names.
- Paragraph spacing (before/after).
- Line spacing.
- Indentation (left, right, first-line).
- Alignment (left, center, right, justify).
- Tab stop positions.
- Border and shading settings.
- Header and footer content (BANGAR ASSOCIATE letterhead).
- Page margins (top, bottom, left, right).
- Paper size and orientation.
- The Kruti Dev sentence structure around any substituted value.

### 6.2 What May Change (Dynamic Fields Only)
- Recipient name and address block text.
- Date field text.
- Vehicle registration number (within Kruti Dev sentence).
- Accident date (within Kruti Dev sentence).
- Injured/claimant name (within Kruti Dev sentence).
- Case number (within Kruti Dev sentence).
- Insurer name (within Kruti Dev body opening and CC line).
- Court location field.
- Claim number field.
- Highlight color of any substituted run (must be removed).

---

## 7. Pagination Requirements

### 7.1 One Page Per Letter (STRICT)
Each generated letter must fit on exactly one page. This is an absolute constraint.

### 7.2 Signature and CC Line
- The signature block ("Regard / (BANGAR ASSOCIATE) / INVESTIGATOR") must appear on the
  same page as the letter body.
- The CC line ("CC: 1. <Insurer Name>, <Branch>") must appear on the same page.
- No page break may appear between the body and the signature/CC.

### 7.3 Multi-Letter Cases
When the case requires both an Insured letter and a Driver letter:
- Generate two separate output files, or combine with an explicit page break between them.
- Reference: `chola_v2.doc` demonstrates the two-letter layout.
- Each letter starts on a fresh page.

### 7.4 Detecting Overflow
After filling, render the .docx to PDF via Word COM and count pages.
A single letter must yield exactly 1 page.

### 7.5 Pagination Guard
If overflow occurs:
1. Log the event.
2. Attempt: reduce paragraph spacing in non-essential paragraphs if safe.
3. Flag for human review if still overflowing.
4. Never reduce font sizes globally.
5. Never restructure the letter.

---

## 8. Master Template Verified Findings (Phase 2)

### 8.1 master_template.doc (source: chola_v1.doc)

| Property | Value |
|----------|-------|
| Original file | chola_v1.doc |
| File size | 53,248 bytes |
| SHA256 (baseline) | D16F9F626B2E970A5ABAE1973986B94DBA056E27F04393A7B4304D8C80782620 |
| File format | OLE2 / Word Binary (Word 97-2003 .doc) |
| FIB magic | 0xA5EC |
| nFib | 193 (Word 97) |
| fComplex | false |
| fEncrypted | false |
| Table stream | 1Table |
| WordDocument stream size | 10,876 bytes |
| Encoding | Kruti Dev (ASCII-range bytes, NOT Unicode Devanagari) |
| Highlight markers | 0 (none found in binary scan) |
| VBA macros | None |
| Structure | Single letter (Insured recipient) |
| Insurer (example) | Cholamandalam M S General Insurance Ltd., Indore branch |
| Letter type | Section 134-C visit notice — injury case |

### 8.2 Identified Dynamic Fields in master_template (from ASCII run extraction)

The following example values were found and are the substitution targets:

| Example Value Found | Field ID | Notes |
|---------------------|----------|-------|
| `Mr. Hare Singh S/o Jam Singh` | recipient.name_english | Recipient line 1 (no role label in v1) |
| `02-Jun-2026` | letter.date | Right-aligned on recipient line |
| `Gularjhiri, Kunj Road` | recipient.address_line1 | |
| `District - Dhar(454 001) M.P.` | recipient.address_line2 | |
| `MP-11-NH-0507` | vehicle.registration_number | Embedded in Kruti Dev sentence |
| `31/01/2026` | accident.date | Embedded in Kruti Dev sentence (DD/MM/YYYY format) |
| `Jhefr yhyk mQZ yhykckbZ ifr eukst` | injured_person.name_kruti | Injured person name in Kruti Dev encoding |
| `0000/2026` | case.case_number | Embedded in Kruti Dev sentence |
| `CLAIM NO. -` + spaces | case.claim_number | Field with trailing spaces — value goes after dash |
| `Indore(MADHYA PRADESH)` | court_location | After "COURT LOCATION :" label |
| `Cholamandalam M S General Insurance Ltd., Indore branch.` | insurance_company.cc_line | CC line |
| `pksykeaMye ,e ,l TkUkjy ba...` | insurance_company.name_kruti | Insurer name in Kruti Dev within body |

### 8.3 Reference File Findings

**chola_v2.doc** (64,512 bytes, SHA256: 4E65CC7D8805913CE740A6BDAA58FE39D28D7F371056156EBDDBBD2796984EC3):
- Contains TWO letters back-to-back: Insured letter + Driver letter.
- Driver letter adds "(driver)" role label after recipient name.
- Insured letter adds "(Insured)" label and "(Claimant)" prefix before claimant name in body.
- Use as reference for role-label insertion strategy.

**hdfc.doc** (55,296 bytes, SHA256: FF261E39E84324BBDC928524F8BF7A3D193FF7E0FF066C8C4FED669EDBC37273):
- Single Insured letter, HDFC Ergo.
- CC line: "CC: 1. H.D.F.C. ERGO General Insurance Ltd., Indore branch."
- Recipient address uses House Number format instead of Gram/Village format.
- Body paragraph structure identical to master.

**tata_aig.doc** (59,392 bytes, SHA256: 8795E5DA1708E4687666292E581162FE85D2876A207214A321C255E435CF6092):
- Single Driver/death letter, TATA AIG.
- CC line: "CC: 1. TATA AIG General Insurance Co. Ltd., Indore branch."
- Contains embedded VBA macros (Macros/VBA/* streams) — do not copy macros.
- Body uses slightly different phrasing for death case vs. injury case.

### 8.4 OLE Streams Present in All Four Files
- `\x01CompObj` — OLE2 metadata
- `\x05DocumentSummaryInformation` — document properties
- `\x05SummaryInformation` — summary properties
- `1Table` — Word table stream (character formatting, paragraph properties)
- `Data` — embedded object data
- `WordDocument` — main document content stream

tata_aig.doc additionally contains:
- `Macros/VBA/ThisDocument`, `Macros/VBA/_VBA_PROJECT`, `Macros/VBA/dir` — embedded VBA

### 8.5 Verified Run-Level Mapping & Inspection Results (RESOLVED)

Following conversion to `.docx` via Word COM and deep run-level inspection with `python-docx`:

1. **Exact Dynamic Field Locations**:
   - `recipient.name_english`: Paragraph 3, Run 0 (Arial, 11pt, bold)
   - `letter.date`: Paragraph 3, Runs 6–9 (Arial, 11pt, bold) — collapsed into Run 6; Runs 7–9 emptied
   - `recipient.address_line1`: Paragraph 4, Run 0 (Arial, 11pt, bold)
   - `recipient.address_line2`: Paragraph 5, Runs 0–6 (Arial, 11pt, bold) — collapsed into Run 0; Runs 1–6 emptied
   - `case.case_number` (Subject): Paragraph 7, Run 6 (Arial, 10pt)
   - `vehicle.registration_number` (Header): Paragraph 8, Run 6 (Arial, 10pt)
   - `accident.date` (Header): Paragraph 9, Run 4 (Arial, 10pt)
   - `case.claim_number`: Paragraph 10, Run 4 (bold, follows `:  ` at Run 3)
   - `court_location`: Paragraph 11, Runs 7–9 — collapsed into Run 7; Runs 8–9 emptied
   - `insurance_company.name_kruti` (Body): Paragraph 13, Runs 1–4 (Kruti Dev 010, 14pt) — collapsed into Run 1; Run 4 suffix ` dh vksj ls` preserved
   - `vehicle.registration_number` (Body): Paragraph 13, Run 11 (Arial)
   - `accident.date` (Body): Paragraph 13, Run 15 (Arial)
   - `injured_person.name_kruti` (Body P1): Paragraph 13, Run 21 (Kruti Dev 010, 14pt)
   - `injured_person.name_kruti` (Body P2): Paragraph 14, Run 0 (Kruti Dev 010, 14pt)
   - `case.case_number` (Body P3): Paragraph 15, Run 1 (Arial, 10pt)
   - `insurance_company.cc_line`: Paragraph 32, Runs 2–14 (Century Gothic, 11pt) — collapsed into Run 2; Runs 3–14 emptied

2. **Font Names Confirmed**:
   - Hindi text: `Kruti Dev 010` (14.0 pt)
   - English header/body text: `Arial` (11.0 pt for addresses, 10.0 pt for values)
   - English signoff & CC line: `Century Gothic` (11.0 pt)

3. **Page Geometry**:
   - Page dimensions: 215.9 mm × 279.4 mm (Letter)
   - Margins: Left 12.7 mm (0.5 in), Right 15.9 mm (0.625 in), Top 20.0 mm (~0.79 in), Bottom 0.0 mm

4. **Multi-Run Placeholders & Collapse Strategy**:
   - Several fields span multiple runs due to Word's internal tokenization (e.g., date `02` `-` `Jun` `-2026`).
   - Substitution strategy: The full replacement text is assigned to the first placeholder run, and subsequent associated placeholder runs are set to `""` (empty string). This preserves paragraph continuity and character properties without leaving stale text.

5. **Highlights**:
   - 0 highlights exist in the XML structure (`w:highlight` is null across all runs).

---

## 9. Word COM Conversion Note

Word 2007 (version 12.0) is available on this machine via COM automation.
`SaveAs2` is not available in Word 2007 — use `SaveAs` instead:
```python
# Word 2007 compatible
doc.SaveAs(dst_path, 12)  # 12 = wdFormatXMLDocument
```

---

*Section 8 was populated during Phase 2 (2026-10-11) based on verified binary and python-docx inspection.*
*All items are verified and complete in templates/master_template_manifest.json.*

Last updated: 2026-10-11

