# CONTROLLED PILOT RUN REPORT — SINGLE REAL PETITION

**Date:** 2026-10-11  
**Project:** PETITION-automation  
**Pilot Document:** `samples/petition_copy_19.pdf`  
**Run ID:** `pilot_single_run`  
**Status:** **ACCEPTED (FINAL USER ACCEPTANCE RECORDED)**  
**Acceptance Timestamp:** 2026-10-11T11:35:48+05:30  

---

## 1. Provenance and Input Verification

| Property | Value | Verification Status |
| :--- | :--- | :---: |
| **Source File** | `samples/petition_copy_19.pdf` | Verified exists |
| **File Size** | 137,285 bytes | Verified |
| **Input SHA-256** | `4E25F83AF623DD81FDDDBAC1AA7BA0BCE824E6DE2AEAC5F24C84A896DDDED445` | Verified |
| **Working Copy** | `output/pilot_single_run/input/petition_copy_19.pdf` | Verified bit-for-bit identical |
| **Working Copy SHA-256** | `4E25F83AF623DD81FDDDBAC1AA7BA0BCE824E6DE2AEAC5F24C84A896DDDED445` | **MATCH** |
| **Master Template SHA-256 (Before)** | `D16F9F626B2E970A5ABAE1973986B94DBA056E27F04393A7B4304D8C80782620` | **MATCH** |
| **Master Template SHA-256 (After)** | `D16F9F626B2E970A5ABAE1973986B94DBA056E27F04393A7B4304D8C80782620` | **MATCH (Pristine)** |

---

## 2. Name Accuracy & Source Verification Audit

High-resolution raster inspection of Page 1 and Page 4 of `samples/petition_copy_19.pdf` resolved two prior OCR token confusions without guessing:

### 1. Vehicle Owner (Respondent No. 02)
- **Source Citation (Page 1):** `02) . नरसिंह पिता गोर्वधन डामोर आयु 50 साल (वाहन चालक) निवासी ग्राम बुचाडुंगरी तहसील रानापुर जिला झाबुआ म०प्र०`
- **Source Citation (Page 4, Para 21-b):** `एवं विपक्षी क्रमांक 02 उक्त वाहन का स्वामी` ("and Respondent No. 02 is the owner of the said vehicle").
- **Audit Finding:** The OCR engine originally misread the caste name `डामोर` as `SHR`, generating `Narsingh S/o Govardhan Shr`. The original Hindi scan clearly reads **डामोर** (`Damor`).
- **Corrected Hindi Name:** `नरसिंह पिता गोर्वधन डामोर`
- **Corrected Transliteration:** `Narsingh S/o Govardhan Damor`
- **Address Line 1:** `Gram Buchadungri, Tahsil Ranapur`
- **Address Line 2:** `District - Jhabua M.P.`

### 2. Driver (Respondent No. 01)
- **Source Citation (Page 1):** `01) दरियावसिंह पिता हटु डामोर आयु 35 साल (वाहन चालक) निवासी ग्राम बुचाडुंगरी तहसील रानापुर जिला झाबुआ म०प्र०`
- **Source Citation (Page 4, Para 21-b):** `विपक्षी क्रं०-01 मोटर सायकल जिसका रजिस्ट्रेशन क्रमांक MP45ZK7118 चला रहा था` ("Respondent No. 01 was driving the motorcycle").
- **Audit Finding:** The OCR engine originally misread `हटु डामोर` as `ee SHIR`, generating `Dariyavsingh S/o Ee Shir`. The original Hindi scan clearly reads **हटु डामोर** (`Hatu Damor`).
- **Corrected Hindi Name:** `दरियावसिंह पिता हटु डामोर`
- **Corrected Transliteration:** `Dariyavsingh S/o Hatu Damor`
- **Address Line 1:** `Gram Buchadungri, Tahsil Ranapur`
- **Address Line 2:** `District - Jhabua M.P.`

---

## 3. Human Review and Explicit Decisions

1. **`case.case_number`**: Unassigned MACT case number at notice stage.  
   - *Decision:* Approved to leave blank in letter reference per R3-02 (`विषय : मो दु दा अधि न. :`).
2. **`claim_number`**: Policy/claim number not stated in petition.  
   - *Decision:* Approved to leave claim number line blank per R3-02 (`CLAIM NO. - :`).
3. **Party Names & Address:** Corrected to match exact Hindi source scan (`Narsingh S/o Govardhan Damor` and `Gram Buchadungri, Tahsil Ranapur`).

---

## 4. Generated Artifacts & Quality Assurance

- **Generated Word Letter:** `output/pilot_single_run/generated_letters/DOC_4E25F83A_petition_copy_19_letter.docx`
- **Generated PDF Letter:** `output/pilot_single_run/generated_letters/DOC_4E25F83A_petition_copy_19_letter.pdf`
- **Rendered 150 DPI Visual Page:** `output/pilot_single_run/rendered_pages/DOC_4E25F83A_petition_copy_19_page_1.png`
- **Page Count (Word COM):** **1**
- **Page Count (PyMuPDF):** **1**
- **Automated QA Validation (QA-01 to QA-10):** **100% PASS**
  - QA-01 (Single Page): PASS
  - QA-02 (Signature & CC on Page 1): PASS
  - QA-03 (No extra blank pages): PASS
  - QA-04 (Zero yellow instructional highlights): PASS
  - QA-05 (Zero template dummy placeholders remaining): PASS
  - QA-06 (Zero character corruption / tofu): PASS
  - QA-07 (Master template hash untouched): PASS

---

## 5. Visual Quality Assessment

Visual inspection of `DOC_4E25F83A_petition_copy_19_page_1.png` confirms:
- **Recipient Block:**
  - `Narsingh S/o Govardhan Damor (Insured)` on left, `11-Oct-2026` on right (no wrapping).
  - `Gram Buchadungri, Tahsil Ranapur`
  - `District - Jhabua M.P.`
- **Body & Typography:**
  - Injured party `झीतरा पिता वालचंद मेंडा` rendered in Kruti Dev 010 with accurate ligatures.
  - Insurer `Bajaj Allianz` and CC line `CC: 1. Bajaj Allianz General Insurance Co. Ltd., Indore branch.` placed cleanly at page bottom.
  - Signature block intact on page 1.
- **Overall Result:** **ACCEPTED**.
