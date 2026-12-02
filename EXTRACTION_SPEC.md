# EXTRACTION_SPEC.md — Hindi PDF Extraction Pipeline Requirements

> Phase 3 must not begin until Phase 2 is complete and approved.
> This document defines what the extraction pipeline must do, not how to implement it.
> Implementation choices are deferred to Phase 3, when template structure is fully known.

---

## 1. Purpose

The extraction pipeline accepts a scanned Hindi motor-accident petition PDF and produces
a `PetitionRecord` JSON object (as defined in DATA_SCHEMA.md) with confidence scores
for every extracted field.

---

## 2. Input Specification

### 2.1 File Format
- Input: PDF file (single or multi-page).
- PDF may be a scanned image (no embedded text layer) or a native PDF with text.
- Both must be handled. The pipeline must detect which case applies.

### 2.2 Language
- Primary language: Hindi (Devanagari script).
- Some petitions may contain mixed Hindi/English text (party names in English, dates in numerals).
- The pipeline must handle both scripts within a single document.

### 2.3 Scan Quality
- Petitions may be of variable scan quality (resolution, skew, noise, partial occlusion).
- Pre-processing (deskew, denoise, binarization) must be applied before OCR.
- If scan quality is too poor to achieve reliable OCR, the extraction report must record this
  and set appropriate low confidence scores — do not guess.

---

## 3. Processing Pipeline Steps

### Step 1: PDF Ingestion
- Load the PDF file.
- Detect whether pages contain embedded text or are image-only.
- For image-only pages: convert each page to a high-resolution image (300 DPI minimum) for OCR.
- For text-bearing pages: extract embedded text directly; fall back to OCR if text is garbled.

### Step 2: Pre-processing (Image Pages)
- Deskew the image.
- Remove noise (Gaussian blur, morphological operations).
- Binarize (Otsu thresholding).
- Upscale if DPI < 300.

### Step 3: OCR
- Primary OCR engine: Tesseract with Hindi language data (`hin`).
- Alternative: Vision LLM API (to be selected during Phase 3 based on accuracy evaluation).
- OCR must be run with a page segmentation mode appropriate for multi-column legal documents.
- Output: raw OCR text with bounding box information per line/word where available.

### Step 4: Text Cleaning
- Remove OCR artifacts (spurious characters, run-together words).
- Normalize whitespace.
- Normalize Devanagari Unicode to NFC.
- Do not alter substantive text.

### Step 5: Structured Extraction
Each of the following field groups must be extracted:
- Case number, court name, filing date, claim number.
- All party roles (claimant, injured person, vehicle owner, insured person, driver, insurance company).
- Vehicle details (registration number, type, make, model).
- Accident details (date, time, location, description).

Extraction strategy (in priority order):
1. Rule-based: regex patterns for structured identifiers (dates, vehicle registration numbers, claim numbers, case numbers).
2. Keyword/context matching: locate fields by proximity to known Hindi legal keywords.
3. LLM-assisted extraction: for unstructured name and address fields.

### Step 6: Role Identification
- Identify which person holds each role.
- Use positional cues (petition structure, headings), explicit labelling in the text, and relationship keywords.
- Assign a confidence score (0.0 to 1.0) to each role assignment.
- Record the source evidence (the exact text passage that supports the identification).
- Flag any role assignment with confidence < 0.80 for human review.
- Do not combine roles without explicit textual evidence.

### Step 7: Transliteration
- For each party with a Hindi name (Devanagari), produce a transliterated English equivalent.
- Transliteration method: ISO 15919 or Hunterian convention (to be confirmed during Phase 3).
- Both the original Hindi and the transliterated form must be stored in the PetitionRecord.
- The transliterated form is not authoritative until reviewed by a human.

### Step 8: Output Generation
- Produce a PetitionRecord JSON object conforming to DATA_SCHEMA.md.
- Produce a human-readable extraction report (text or Markdown) alongside the JSON.
- The report must list: all extracted fields, all blank fields, all low-confidence fields,
  all human-review flags, and the OCR engine used.

---

## 4. Extraction Rules

| Rule ID | Rule |
|---------|------|
| EX-01   | Never infer a field value that is not supported by text found in the petition or supplied source material. |
| EX-02   | If a field is not found or is ambiguous, set it to null in JSON and leave it blank in the letter. |
| EX-03   | Do not insert "Unknown", "N/A", "Not legible", or any similar string into any field. |
| EX-04   | Preserve all exact alphanumeric identifiers (case numbers, vehicle registration numbers, claim numbers) character-for-character, including leading zeros. |
| EX-05   | Do not auto-complete partial vehicle registration numbers. |
| EX-06   | If the same person appears to hold multiple roles, create separate party entries with separate confidence scores and separate source evidence for each role. |
| EX-07   | The insurance company must be identified from the petition text. Do not guess the company from the vehicle type or geographic cues alone. |
| EX-08   | Dates must be normalized to YYYY-MM-DD format. If only a partial date is found, record what is available (e.g., "2025-03" for month-year only) and flag for review. |
| EX-09   | All fields in the extraction report are mandatory, even if their value is null. |
| EX-10   | Transliteration must not change the meaning or identity of a name. If the transliteration is ambiguous, prefer the more conservative form and flag for review. |

---

## 5. Confidence Scoring

### 5.1 Per-Field Score
A float between 0.0 and 1.0 representing the extractor''s confidence in the extracted value.

| Score Range | Interpretation |
|-------------|----------------|
| >= 0.90     | High confidence. Accept automatically (still logged). |
| 0.80 – 0.89 | Acceptable. Accept but log. |
| 0.60 – 0.79 | Low confidence. Set review_flag = true. Leave field blank in letter unless overridden by human. |
| < 0.60      | Very low. Do not use in the letter. Log as extraction failure. |

### 5.2 Overall Confidence
The overall confidence for a PetitionRecord is the minimum of:
- The confidence of any field that was actually populated (excluding null fields).

If overall confidence < 0.80, the document must be flagged for human review before any
letter is generated.

### 5.3 Confidence Factors
Contributing factors (to be weighted during Phase 3 implementation):
- OCR character-level confidence scores.
- Number of corroborating occurrences of the same value in the document.
- Presence of expected formatting cues (e.g., date in expected date context).
- Absence of contradictory values elsewhere in the document.

---

## 6. Known Challenges

| Challenge | Mitigation |
|-----------|------------|
| Handwritten annotations in the margin | Exclude margin regions from OCR where possible. |
| Stamp impressions overlapping text | Pre-process to separate foreground text from stamp ink. |
| Low-quality scans with broken characters | Apply morphological reconstruction before OCR. |
| Multiple spellings of the same name across pages | De-duplicate and select the highest-confidence occurrence. |
| Hindi dates written in words (e.g., "पंद्रह मार्च दो हजार पच्चीस") | Implement a Hindi date-word-to-date parser. |
| Legacy Devanagari encoding in scanned documents | Identify encoding from context; normalize to Unicode NFC after OCR. |
| Insurance company name abbreviated or misspelled | Maintain a lookup table of known insurer names and common abbreviations. |

---

## 7. Insurer Name Lookup Table (Initial)

| Canonical Name                              | Common Variations |
|---------------------------------------------|-------------------|
| Cholamandalam MS General Insurance Co. Ltd. | Chola, Chola MS, Cholamandalam |
| HDFC Ergo General Insurance Co. Ltd.        | HDFC Ergo, HDFC, HDFC General |
| Tata AIG General Insurance Co. Ltd.         | Tata AIG, TATA AIG, Tata |
| ICICI Lombard General Insurance Co. Ltd.    | ICICI Lombard, ICICI, Lombard |

> Expand this table as additional insurers are encountered.

---

## 8. Inputs Required to Begin Phase 3

The following must be available before Phase 3 implementation begins:

- [ ] At least one representative sample petition PDF in `samples/`.
- [ ] Phase 2 template inspection complete (template manifest files created).
- [ ] OCR engine decision made (Tesseract vs. Vision LLM) with rationale documented.
- [ ] Hindi-to-English transliteration library selected and validated.
- [ ] Confidence threshold configuration reviewed and approved.

---

Last updated: 2026-10-11
