# DATA_SCHEMA.md — Structured Fields for Extracted Petition Information

> This schema defines every field that the extraction pipeline (Phase 3) must populate and
> that the template filler (Phase 2) must consume. All field IDs are canonical — use them
> consistently in code, templates, logs, and tests.

---

## 1. Top-Level Record: PetitionRecord

A `PetitionRecord` is a single JSON object produced for each petition PDF. It contains:
- Case-level metadata.
- A list of identified parties, each with their role and fields.
- A list of extracted event/vehicle fields.
- An extraction report (confidence scores and flags).

```json
{
  "petition_record_version": "1.0",
  "source_file": "path/to/petition.pdf",
  "extracted_on": "ISO-8601 datetime",
  "extraction_report": { ... },
  "case": { ... },
  "parties": [ ... ],
  "vehicle": { ... },
  "accident": { ... }
}
```

---

## 2. Case-Level Fields

| Field ID           | Type    | Description | Example |
|--------------------|---------|-------------|---------|
| case.case_number   | string  | Court case / petition number. Preserve all characters and leading zeros. | "MVC/123/2025" |
| case.court_name    | string  | Name of the court where the petition is filed. | "Motor Accident Claims Tribunal, Jaipur" |
| case.filing_date   | string  | Date petition was filed. Format: YYYY-MM-DD. | "2025-03-15" |
| case.claim_number  | string  | Insurance claim number if present. Preserve leading zeros. | "CHO/2025/00456" |

---

## 3. Party Roles

Each party entry has the following base structure:

```json
{
  "role": "claimant | injured_person | vehicle_owner | insured_person | driver | insurance_company",
  "name_hindi": "Hindi name as extracted (Devanagari Unicode)",
  "name_english": "Transliterated English name",
  "address_line1": "",
  "address_line2": "",
  "city": "",
  "state": "",
  "pincode": "",
  "confidence": 0.95,
  "review_flag": false,
  "source_evidence": "Quote from petition text that supports this identification"
}
```

### 3.1 Claimant (role: "claimant")
The person who filed the petition.

| Field ID                    | Type    | Notes |
|-----------------------------|---------|-------|
| claimant.name_hindi         | string  | As found in petition (Devanagari). |
| claimant.name_english       | string  | Transliterated. |
| claimant.address_line1      | string  | |
| claimant.address_line2      | string  | |
| claimant.city               | string  | |
| claimant.state              | string  | |
| claimant.pincode            | string  | Preserve leading zeros. |
| claimant.confidence         | float   | 0.0 – 1.0 |
| claimant.review_flag        | boolean | True if confidence < threshold. |
| claimant.source_evidence    | string  | |

### 3.2 Injured Person (role: "injured_person")
The person who was injured. May be the same as the claimant or different.

| Field ID                        | Type    | Notes |
|---------------------------------|---------|-------|
| injured_person.name_hindi       | string  | |
| injured_person.name_english     | string  | |
| injured_person.injury_type      | string  | e.g., "death", "permanent disability", "grievous hurt" |
| injured_person.confidence       | float   | |
| injured_person.review_flag      | boolean | |
| injured_person.source_evidence  | string  | |

### 3.3 Vehicle Owner / Registered Owner (role: "vehicle_owner")
The person in whose name the vehicle is registered.

| Field ID                        | Type    | Notes |
|---------------------------------|---------|-------|
| vehicle_owner.name_hindi        | string  | |
| vehicle_owner.name_english      | string  | |
| vehicle_owner.address_line1     | string  | |
| vehicle_owner.address_line2     | string  | |
| vehicle_owner.city              | string  | |
| vehicle_owner.state             | string  | |
| vehicle_owner.pincode           | string  | |
| vehicle_owner.confidence        | float   | |
| vehicle_owner.review_flag       | boolean | |
| vehicle_owner.source_evidence   | string  | |

### 3.4 Insured Person (role: "insured_person")
The person named on the insurance policy. May be the same as vehicle_owner or different.

| Field ID                        | Type    | Notes |
|---------------------------------|---------|-------|
| insured_person.name_hindi       | string  | |
| insured_person.name_english     | string  | |
| insured_person.policy_number    | string  | |
| insured_person.confidence       | float   | |
| insured_person.review_flag      | boolean | |
| insured_person.source_evidence  | string  | |

### 3.5 Driver (role: "driver")
The person driving the vehicle at the time of the accident.

| Field ID                    | Type    | Notes |
|-----------------------------|---------|-------|
| driver.name_hindi           | string  | |
| driver.name_english         | string  | |
| driver.license_number       | string  | Preserve exactly as found. |
| driver.confidence           | float   | |
| driver.review_flag          | boolean | |
| driver.source_evidence      | string  | |

### 3.6 Insurance Company (role: "insurance_company")
The insurer named in the petition or policy.

| Field ID                            | Type    | Notes |
|-------------------------------------|---------|-------|
| insurance_company.name              | string  | Full company name as found. |
| insurance_company.branch            | string  | Branch name if explicitly stated; blank otherwise. |
| insurance_company.policy_number     | string  | |
| insurance_company.template_slug     | string  | Maps to a template file. e.g., "chola", "hdfc" |
| insurance_company.confidence        | float   | |
| insurance_company.review_flag       | boolean | |
| insurance_company.source_evidence   | string  | |

---

## 4. Vehicle Fields

| Field ID                    | Type    | Description | Notes |
|-----------------------------|---------|-------------|-------|
| vehicle.registration_number | string  | Vehicle registration number. | Preserve exactly; no reformatting. |
| vehicle.type                | string  | e.g., "truck", "motorcycle", "bus", "car" | |
| vehicle.make                | string  | e.g., "Tata", "Bajaj" | |
| vehicle.model               | string  | | |
| vehicle.confidence          | float   | | |

---

## 5. Accident Fields

| Field ID                    | Type    | Description | Notes |
|-----------------------------|---------|-------------|-------|
| accident.date               | string  | Date of accident. Format: YYYY-MM-DD. | Leave blank if not reliably found. |
| accident.time               | string  | Time of accident (HH:MM 24h) if mentioned. | |
| accident.location           | string  | Location description as found in petition. | |
| accident.description        | string  | Brief factual description from petition text. | |
| accident.confidence         | float   | | |

---

## 6. Extraction Report

```json
{
  "extraction_report": {
    "ocr_engine": "tesseract | vision_llm | hybrid",
    "ocr_language": "hin",
    "overall_confidence": 0.88,
    "review_required": false,
    "missing_fields": ["driver.name_hindi", "accident.time"],
    "low_confidence_fields": [
      {
        "field_id": "vehicle_owner.name_hindi",
        "confidence": 0.61,
        "extracted_value": "...",
        "reason": "text partially obscured"
      }
    ],
    "notes": ""
  }
}
```

---

## 7. Field Constraints

| Constraint | Detail |
|------------|--------|
| Leading zeros | Must be preserved in: case_number, claim_number, pincode, policy_number, registration_number, license_number. |
| Missing fields | A missing field must be represented as `null` in JSON and as a blank (empty string) in the generated letter. Never insert placeholder text. |
| Confidence threshold | Default: 0.80. Fields below this threshold must have `review_flag: true`. The threshold may be adjusted per deployment. |
| Role uniqueness | Each role should appear at most once in the parties list, except where the petition explicitly names multiple people in the same role. |
| Role separation | No field from one role may be auto-copied to another role without explicit source evidence. |

---

## 8. Schema Versioning

The schema version is recorded in `petition_record_version`. Increment the minor version
for backward-compatible additions; increment the major version for breaking changes.

| Version | Date       | Changes |
|---------|------------|---------|
| 1.0     | 2026-10-11 | Initial schema definition. |

---

Last updated: 2026-10-11
