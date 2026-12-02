"""
Structured Legal Petition Parser
Extracts MACT petition data adhering strictly to DATA_SCHEMA.md.
Extracts court, case, claimant, injured, owner, driver, insurer, vehicle, and accident details
with evidence snippet and confidence score per field.
Never guesses values that are absent or placeholder dots in the petition text.
Universal architecture supporting diverse layouts, party counts, and document formats.
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from utils.kruti_dev import unicode_to_kruti_dev
from utils.transliteration import transliterate_hindi_name, transliterate_word


# Comprehensive Insurer Name Lookup (from EXTRACTION_SPEC.md and IRDAI registered general insurers)
INSURER_LOOKUP = [
    {
        "keywords": ["चोलमण्डलम्", "चोला", "चौलामण्डलम", "चौला", "cholamandalam", "chola"],
        "canonical_name": "Cholamandalam M S General Insurance Ltd.",
        "kruti_dev_name": "pksykeaMye ,e ,l TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "chola"
    },
    {
        "keywords": ["एचडीएफसी", "एच.डी.एफ.सी.", "hdfc"],
        "canonical_name": "H.D.F.C. ERGO General Insurance Ltd.",
        "kruti_dev_name": ",,p-Mh-,Q-lh- bjxks TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "hdfc"
    },
    {
        "keywords": ["टाटा एआईजी", "टाटा ए.आई.जी.", "tata aig", "tata"],
        "canonical_name": "TATA AIG General Insurance Co. Ltd.",
        "kruti_dev_name": "VkVk ,-vkbZ-th- TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "tata_aig"
    },
    {
        "keywords": ["आईसीआईसीआई", "आई सी आई सी आई", "लम्बार्ड", "लॉम्बार्ड", "icici", "lombard"],
        "canonical_name": "ICICI Lombard General Insurance Co. Ltd.",
        "kruti_dev_name": "vkbZ-lh-vkbZ-lh-vkbZ- yksEckMZ TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "icici_lombard"
    },
    {
        "keywords": ["बजाज", "bajaj", "एलायंस", "आलियांज", "allianz"],
        "canonical_name": "Bajaj Allianz General Insurance Co. Ltd.",
        "kruti_dev_name": "ctkt ,fy;kat TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "bajaj"
    },
    {
        "keywords": ["एसबीआई", "एस.बी.आई.", "एसबीआइ", "sbi general", "sbi", "sbl"],
        "canonical_name": "SBI General Insurance Co. Ltd.",
        "kruti_dev_name": ",l-ch-vkbZ- TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "sbi_general"
    },
    {
        "keywords": ["रिलायंस", "reliance"],
        "canonical_name": "Reliance General Insurance Co. Ltd.",
        "kruti_dev_name": "fjyk;al TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "reliance"
    },
    {
        "keywords": ["न्यू इंडिया", "new india", "द न्यू इंडिया"],
        "canonical_name": "The New India Assurance Co. Ltd.",
        "kruti_dev_name": "fn U;w bafM;k ,’;ksjsal dEiuh fy-",
        "short_name": "new_india"
    },
    {
        "keywords": ["नेशनल इंश्यो", "नेशनल इन्श्यो", "नेशनल बीमा", "national insurance"],
        "canonical_name": "National Insurance Co. Ltd.",
        "kruti_dev_name": "us’kuy ba’;ksjsal dEiuh fy-",
        "short_name": "national"
    },
    {
        "keywords": ["ओरिएंटल", "ओरियेंटल", "oriental"],
        "canonical_name": "The Oriental Insurance Co. Ltd.",
        "kruti_dev_name": "fn vksfj;UVy ba’;ksjsal dEiuh fy-",
        "short_name": "oriental"
    },
    {
        "keywords": ["यूनाइटेड इंडिया", "युनाइटेड इंडिया", "united india"],
        "canonical_name": "United India Insurance Co. Ltd.",
        "kruti_dev_name": ";wukbVsM bafM;k ba’;ksjsal dEiuh fy-",
        "short_name": "united_india"
    },
    {
        "keywords": ["गो डिजिट", "गोडिजिट", "डिजिट", "go digit", "godigit", "260 digit"],
        "canonical_name": "Go Digit General Insurance Ltd.",
        "kruti_dev_name": "xks fMftV TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "go_digit"
    },
    {
        "keywords": ["कोटक महिन्द्रा", "कोटक महिंद्रा", "कोटक", "ज़्यूरिख", "ज्यूरिख", "kotak", "zurich"],
        "canonical_name": "Zurich Kotak General Insurance Co. Ltd.",
        "kruti_dev_name": "dksVd TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "kotak"
    },
    {
        "keywords": ["श्रीराम", "shriram"],
        "canonical_name": "Shriram General Insurance Co. Ltd.",
        "kruti_dev_name": "Jhjke TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "shriram"
    },
    {
        "keywords": ["इफ्को", "इईफको", "इफको", "टोकियो", "टोकियों", "iffco", "tokio"],
        "canonical_name": "IFFCO Tokio General Insurance Co. Ltd.",
        "kruti_dev_name": "b¶dks Vksfd;ks TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "iffco_tokio"
    },
    {
        "keywords": ["फ्यूचर जनराली", "फ्यूचर जनरल", "फ्यूचर", "future generali"],
        "canonical_name": "Future Generali India Insurance Co. Ltd.",
        "kruti_dev_name": "¶;wpj tujkyh bafM;k ba’;ksjsal dEiuh fy-",
        "short_name": "future_generali"
    },
    {
        "keywords": ["रॉयल सुन्दरम", "रॉयल सुंदरम", "royal sundaram"],
        "canonical_name": "Royal Sundaram General Insurance Co. Ltd.",
        "kruti_dev_name": "jkW;y lqUnje TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "royal_sundaram"
    },
    {
        "keywords": ["मैग्मा", "magma"],
        "canonical_name": "Magma HDI General Insurance Co. Ltd.",
        "kruti_dev_name": "eSXek ,pMhvkbZ TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "magma_hdi"
    },
    {
        "keywords": ["लिबर्टी", "liberty"],
        "canonical_name": "Liberty General Insurance Ltd.",
        "kruti_dev_name": "fycVhZ TkUkjy ba’;ksjsal fy-",
        "short_name": "liberty"
    },
    {
        "keywords": ["यूनिवर्सल सोम्पो", "युनिवर्सल सोम्पो", "universal sompo"],
        "canonical_name": "Universal Sompo General Insurance Co. Ltd.",
        "kruti_dev_name": ";wfuolZy lkSEiks TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "universal_sompo"
    },
    {
        "keywords": ["एको", "acko"],
        "canonical_name": "Acko General Insurance Ltd.",
        "kruti_dev_name": ",dks TkUkjy ba’;ksjsal fy-",
        "short_name": "acko"
    },
    {
        "keywords": ["नवी जनरल", "navi general", "navi insurance"],
        "canonical_name": "Navi General Insurance Ltd.",
        "kruti_dev_name": "uoh TkUkjy ba’;ksjsal fy-",
        "short_name": "navi"
    },
    {
        "keywords": ["रहेजा", "raheja"],
        "canonical_name": "Raheja QBE General Insurance Co. Ltd.",
        "kruti_dev_name": "jgestk D;wchbZ TkUkjy ba’;ksjsal dEiuh fy-",
        "short_name": "raheja_qbe"
    }
]

# Standard Madhya Pradesh Districts & Administrative Sub-divisions
MP_DISTRICT_MAP = {
    "धार": "Dhar", "घार": "Dhar", "झाबुआ": "Jhabua", "इन्दौर": "Indore", "इंदौर": "Indore",
    "उज्जैन": "Ujjain", "भोपाल": "Bhopal", "देवास": "Dewas", "ग्वालियर": "Gwalior",
    "जबलपुर": "Jabalpur", "रतलाम": "Ratlam", "सीहोर": "Sehore", "सागर": "Sagar",
    "रीवा": "Rewa", "सतना": "Satna", "विदिशा": "Vidisha", "रायसेन": "Raisen",
    "खरगोन": "Khargone", "खंडवा": "Khandwa", "बड़वानी": "Barwani", "अलीराजपुर": "Alirajpur",
    "मंदसौर": "Mandsaur", "नीमच": "Neemuch", "शाजापुर": "Shajapur", "आगर": "Agar Malwa",
    "राजगढ़": "Rajgarh", "होशंगाबाद": "Hoshangabad", "नर्मदापुरम": "Narmadapuram",
    "हरदा": "Harda", "बैतूल": "Betul", "छिंदवाड़ा": "Chhindwara", "सिवनी": "Seoni",
    "बालाघाट": "Balaghat", "मंडला": "Mandla", "डिंडोरी": "Dindori", "नरसिंहपुर": "Narsinghpur",
    "कटनी": "Katni", "दमोह": "Damoh", "पन्ना": "Panna", "छतरपुर": "Chhatarpur",
    "टीकमगढ़": "Tikamgarh", "निवाड़ी": "Niwari", "शिवपुरी": "Shivpuri", "गुना": "Guna",
    "अशोकनगर": "Ashoknagar", "दतिया": "Datia", "भिंड": "Bhind", "मुरैना": "Morena",
    "श्योपुर": "Sheopur", "शहडोल": "Shahdol", "उमरिया": "Umaria", "अनूपपुर": "Anuppur",
    "सीधी": "Sidhi", "सिंगरौली": "Singrauli"
}

MP_SUBDIVISIONS = {
    "कुक्षी": ("Kukshi", "Dhar"),
    "मनावर": ("Manawar", "Dhar"),
    "सरदारपुर": ("Sardarpur", "Dhar"),
    "बदनावर": ("Badnawar", "Dhar"),
    "धरमपुरी": ("Dharampuri", "Dhar"),
    "रानापुर": ("Ranapur", "Jhabua"),
    "थांदला": ("Thandla", "Jhabua"),
    "पेटलावद": ("Petlawad", "Jhabua"),
    "महू": ("Mhow", "Indore"),
    "सांवेर": ("Sanwer", "Indore"),
    "देपालपुर": ("Depalpur", "Indore"),
    "तराना": ("Tarana", "Ujjain"),
    "महिदपुर": ("Mahidpur", "Ujjain"),
    "खाचरौद": ("Khachrod", "Ujjain"),
    "नागदा": ("Nagda", "Ujjain"),
    "जावरा": ("Jaora", "Ratlam"),
    "आलोट": ("Alot", "Ratlam")
}

# Number words for Hindi compensation amounts
HINDI_NUM_WORDS = {
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6, "छ:": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पन्द्रह": 15, "पंद्रह": 15, "पन्द्रद": 15, "सोलह": 16, "सत्रह": 17,
    "अठारह": 18, "उन्नीस": 19, "बीस": 20, "इक्कीस": 21, "बाईस": 22, "तेईस": 23, "चौबीस": 24, "पच्चीस": 25, "छब्बीस": 26,
    "सत्ताईस": 27, "अट्ठाईस": 28, "उनतीस": 29, "तीस": 30, "इकतीस": 31, "बत्तीस": 32, "तैंतीस": 33, "चौंतीस": 34, "पैंतीस": 35,
    "छत्तीस": 36, "सैंतीस": 37, "अड़तीस": 38, "उनतालीस": 39, "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90
}


HINDI_MONTH_MAP = {
    "जनवरी": 1, "फरवरी": 2, "मार्च": 3, "अप्रैल": 4, "अप्रेल": 4,
    "मई": 5, "जून": 6, "जुलाई": 7, "अगस्त": 8,
    "सितम्बर": 9, "सितंबर": 9, "अक्टूबर": 10, "अक्तूबर": 10,
    "नवम्बर": 11, "नवंबर": 11, "दिसम्बर": 12, "दिसंबर": 12,
}

HINDI_STATE_PREFIX_MAP = {
    "एमपी": "MP", "मप्र": "MP",
    "आरजे": "RJ", "एमएच": "MH", "जीजे": "GJ", "यूपी": "UP",
    "सीजी": "CG", "डीएल": "DL", "एचआर": "HR", "पीबी": "PB",
    "केए": "KA", "टीएन": "TN", "एपी": "AP", "टीएस": "TS",
    "बीआर": "BR", "डब्ल्यूबी": "WB", "ओडी": "OD", "यूके": "UK",
}

HINDI_LETTER_TOKENS = sorted([
    ("डब्ल्यू", "W"), ("डबल्यू", "W"), ("डब्लू", "W"),
    ("क्यू", "Q"), ("क्यु", "Q"),
    ("व्ही", "V"), ("जेड", "Z"), ("ज़ेड", "Z"), ("जड", "Z"),
    ("वाई", "Y"), ("वाय", "Y"),
    ("एक्स", "X"), ("एच", "H"), ("एफ", "F"), ("एल", "L"),
    ("एम", "M"), ("एन", "N"), ("आर", "R"), ("एस", "S"),
    ("ए", "A"), ("ऐ", "A"), ("बी", "B"), ("सी", "C"),
    ("डी", "D"), ("ई", "E"), ("इ", "E"), ("जी", "G"),
    ("आई", "I"), ("जे", "J"), ("के", "K"), ("ओ", "O"),
    ("पी", "P"), ("टी", "T"), ("यू", "U"), ("वी", "V"),
], key=lambda x: len(x[0]), reverse=True)


def hindi_letters_to_latin(text: str) -> str:
    """Converts Devanagari phonetic letter names (e.g. 'जेड.एच.') into Latin letters ('ZH')."""
    cleaned = re.sub(r"[\s.\-_/]+", "", text.strip())
    out = []
    i = 0
    while i < len(cleaned):
        if cleaned[i].isascii() and cleaned[i].isalpha():
            out.append(cleaned[i].upper())
            i += 1
            continue
        matched = False
        for hi_tok, lat in HINDI_LETTER_TOKENS:
            if cleaned.startswith(hi_tok, i):
                out.append(lat)
                i += len(hi_tok)
                matched = True
                break
        if not matched:
            i += 1
    return "".join(out)


def clean_text_line(line: str) -> str:
    """Normalize line whitespace and remove stray symbols."""
    return re.sub(r"\s+", " ", line).strip()


def strip_party_form_labels(text: str) -> str:
    """Strips leading statutory form labels and stray punctuation from extracted party names."""
    if not text:
        return ""
    cleaned = clean_text_line(text).strip(" —–-[]|():;>.,=।")
    # Remove partial OCR form-label prefixes like "व पिता का जाम :;", "व पिता. :- ", "और पिता का | : ", or "आहत व्यक्ति का नाम :"
    cleaned = re.sub(
        r"^.*?(?:(?:व|और)\s*(?:पिता|पति)(?:\s*का)?(?:\s*(?:नाम|जाम))?|पिता\s*का\s*(?:नाम|जाम)|पति\s*का\s*(?:नाम|जाम)|आहत\s*व्यक्ति(?:\s*का\s*(?:नाम|जाम))?|घायल\s*का\s*नाम|मृतक\s*का\s*नाम|नाम\s*व\s*पता)\s*[:;>\-–.|]*\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip(" —–-[]|():;>.,=।")
    label_pat = (
        r"^(?:"
        r"(?:आहत|घायल|मृतक|जाहत)\s*(?:व्यक्ति)?\s*का\s*(?:पूरा\s*)?(?:नाम|जाम|ST\s*OH)(?:\s*व\s*(?:पिता|पति)\s*का\s*(?:नाम|जाम))?"
        r"|(?:प्रार्थी|आवेदक|वाहन\s*स्वामी|वाहन\s*मालिक|वाहन\s*चालक)\s*का\s*नाम"
        r"|(?:व|और)\s*(?:पिता|पति|माता)(?:\s*का)?(?:\s*(?:नाम|जाम))?"
        r"|(?:पिता|पति|माता)\s*का\s*नाम"
        r"|(?:प्रार्थी|आवेदक|शपथकर्ता|चालक|स्वामी|मालिक|वाहन\s*चालक|वाहन\s*स्वामी|वाहन\s*मालिक)"
        r"|नाम|पता"
        r")\s*[:;>\-–.|]*\s*"
    )
    for _ in range(4):
        next_c = re.sub(label_pat, "", cleaned, flags=re.IGNORECASE).strip(" —–-[]|():;>.,=।")
        if next_c == cleaned:
            break
        cleaned = next_c
    return cleaned


def is_affidavit_boilerplate(text: str) -> bool:
    """Returns True if text contains affidavit/verification boilerplate that must never be a party name."""
    if not text:
        return False
    return bool(re.search(r"मैं\s*प्रार्थी|मे\s*प्रार्थी|मैं\s*शपथकर्ता|शपथपूर्वक|सत्यापन|प्रमाणिकरण|सत्य\s*प्रतिज्ञा", text))


def find_mp_district_in_text(text: str) -> Optional[str]:
    """Finds an MP district name in Devanagari text using strict Devanagari word boundaries (so 'धारा' never matches 'धार')."""
    if not text:
        return None
    for dist_hi, dist_en in MP_DISTRICT_MAP.items():
        if re.search(rf"(?<![\u0900-\u097F]){re.escape(dist_hi)}(?![\u0900-\u097F])", text):
            return dist_en
    return None


def sanitize_hindi_party_name(name: str) -> Tuple[str, bool]:
    """
    Detects and removes corrupted standalone Latin OCR tokens (e.g. 'SHR', 'ee SHIR', 'war', 'aes)')
    inside Devanagari party names, and normalizes common OCR diacritic specks on relation words.
    Returns (cleaned_name, had_latin_noise).
    """
    if not name:
        return "", False
    # Fix OCR specks on relation word: 'पिंता' / 'पित्ता' -> 'पिता'
    norm_name = re.sub(r"(?<=\s)(?:पिंता|पित्ता)(?=\s)", "पिता", name)
    has_deva = bool(re.search(r"[\u0900-\u097F]", norm_name))
    latin_tokens = re.findall(r"[A-Za-z]{2,}", norm_name)
    if not has_deva or not latin_tokens:
        return clean_text_line(norm_name).strip(" ,.-()[]"), False

    cleaned = re.sub(r"[A-Za-z0-9()\[\]|]+", " ", norm_name)
    cleaned = clean_text_line(cleaned).strip(" ,.-:;—–")
    return cleaned, True


def combine_item01_item02_names(name_01: str, relation: str, name_02: str) -> str:
    """
    Combines Item 01 and Item 02 with relation (पिता/पति/बेवा),
    dropping duplicated trailing surname from Item 01 (e.g. 'झीतरा मेंडा' + 'वालचंद मेंडा' -> 'झीतरा पिता वालचंद मेंडा').
    """
    n1 = clean_text_line(name_01).strip(" ,.-")
    n2 = clean_text_line(name_02).strip(" ,.-")
    t1 = n1.split()
    t2 = n2.split()
    if len(t1) >= 2 and len(t2) >= 2 and t1[-1] == t2[-1]:
        n1 = " ".join(t1[:-1])
    return f"{n1} {relation} {n2}"


NON_MP_STATE_MAP = [
    (r"राजस्थान", "Rajasthan"),
    (r"हरियाणा", "Haryana"),
    (r"गुजरात", "Gujarat"),
    (r"महाराष्ट्र", "Maharashtra"),
    (r"उत्तर\s*प्रदेश", "U.P."),
    (r"छत्तीसगढ़", "Chhattisgarh"),
]


def extract_multiline_address(block_text: str, fallback_text: str = "") -> Tuple[str, str]:
    """
    Extracts full multi-line Hindi address from a party block and splits into:
      (address_line1_hindi_or_eng, address_line2_eng)
    Strips mobile numbers, role tags, and stray OCR artifacts.
    """
    if not block_text:
        return "", ""
    # Capture from निवासी / नि. ग्राम / पता / ठिकाना / कार्यालय / साकिन / म.नं. across multiple lines up to role tag
    addr_m = re.search(
        r"(?:निवासी|नि\.\s*ग्राम|नि\.|पता|ठिकाना|कार्यालय|साकिन|म\.नं\.)\s*[:\-–—]?\s*([\s\S]+?)(?=\(\s*(?:वाहन|चालक|स्वामी|मालिक|पंजीकृत|प्रश्नगत|दुर्घटना)|\[\s*(?:मालिक|चालक|वाहन)|वाहन\s*(?:चालक|स्वामी|मालिक)|$)",
        block_text,
    )
    raw_addr = clean_text_line(addr_m.group(1)) if addr_m else ""
    if not raw_addr:
        # Fallback: look for ग्राम / वार्ड / म.नं. / रोड / सेक्टर directly in block
        loc_m = re.search(r"((?:ग्राम|वार्ड|म\.नं\.|मकान|रोड|मार्ग|मोहल्ला|कॉलोनी|सेक्टर|डी\s*\d)[^\n()\[\]]+)", block_text)
        raw_addr = clean_text_line(loc_m.group(1)) if loc_m else ""

    # Strip mobile numbers and trailing noise
    raw_addr = re.sub(r"(?:मोबा(?:ईल|इल)?\.?|मो\.?|mob\.?)\s*[:\-–]?\s*[0-9०-९\-\s]{7,16}", "", raw_addr, flags=re.IGNORECASE)
    raw_addr = re.sub(r"\b[6-9][0-9]{9}\b", "", raw_addr)
    raw_addr = re.sub(r"AoWo|ao\s*wo|\(?\s*म\.?\s*प्र\.?\s*\)?|\(?\s*मपप्र\s*\)?", "", raw_addr, flags=re.IGNORECASE)
    raw_addr = clean_text_line(raw_addr).strip(" ,.-:;")

    # Extract District for Line 2
    dist_m = re.search(r"जिला[\s\-:–]*([^\s,.\n()\[\]]+)", block_text)

    # Detect non-MP state: prefer state mentioned right after 'जिला <District>' so earlier addresses in block don't override
    state_label = "M.P."
    state_search_zone = block_text[dist_m.end():dist_m.end() + 40] if dist_m else block_text
    for st_pat, st_en in NON_MP_STATE_MAP:
        if re.search(st_pat, state_search_zone):
            state_label = st_en
            break
    if state_label == "M.P." and not dist_m:
        for st_pat, st_en in NON_MP_STATE_MAP:
            if re.search(st_pat, block_text):
                state_label = st_en
                break

    addr2 = ""
    if dist_m:
        d_cand = dist_m.group(1).strip(" ,.-")
        # Require Devanagari or known district; reject 2-char Latin OCR garbage like 'Sd' / 'Sk'
        if re.search(r"[\u0900-\u097F]{2,}", d_cand):
            d_en = MP_DISTRICT_MAP.get(d_cand, transliterate_word(d_cand))
            if d_en and len(d_en) >= 2:
                addr2 = f"District - {d_en} ({state_label})"
    if not addr2:
        found_d = find_mp_district_in_text(block_text)
        if not found_d and state_label != "M.P.":
            # Non-MP address without explicit 'जिला' (e.g. 'जयपुर राजस्थान', 'पानीपत करनाल हरियाणा')
            m_city = re.search(r"([^\s,.\n()]+)\s+(?:राजस्थान|हरियाणा|गुजरात|महाराष्ट्र)", block_text)
            if m_city:
                c_en = transliterate_word(m_city.group(1).strip())
                if c_en and len(c_en) >= 2:
                    addr2 = f"District - {c_en} ({state_label})"
        elif not found_d and fallback_text:
            found_d = find_mp_district_in_text(fallback_text)
        if found_d and not addr2:
            addr2 = f"District - {found_d} ({state_label})"

    # Line 1: locality/village/house/tehsil/PS before जिला (or state for non-MP)
    addr1 = re.sub(r"\s*,?\s*जिला.*$", "", raw_addr).strip(" ,.-:;")
    if state_label != "M.P.":
        addr1 = re.sub(r"\s*(?:राजस्थान|हरियाणा|गुजरात|महाराष्ट्र).*$", "", addr1).strip(" ,.-:;")
    # Strip trailing dangling 'तह. व' / 'तहसील व' / 'थाना व' left when 'जिला ...' was removed
    addr1 = re.sub(r"\s*,?\s*(?:तहसील|तह\.?|थाना)\s*(?:व|एवं|और)?\s*$", "", addr1).strip(" ,.-:;")
    if not addr1 and raw_addr:
        addr1 = raw_addr[:80].strip(" ,.-:;")
    return addr1, addr2


def normalize_date_str(raw: str) -> Optional[str]:
    """
    Normalizes DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY, DD/MM/YY, or '14 दिसम्बर 2025'
    (with optional spaces and Devanagari digits) to DD/MM/YYYY. Returns None if invalid.
    """
    if not raw:
        return None
    trans = raw.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    m = re.search(r"([0-9]{1,2})\s*[\/\-\.।]\s*([0-9]{1,2})\s*[\/\-\.।]\s*([0-9]{4})", trans)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= day <= 31 and 1 <= month <= 12 and 1900 <= year <= 2099:
            return f"{day:02d}/{month:02d}/{year}"
        return None
    m2 = re.search(r"([0-9]{1,2})\s*[\/\-\.।]\s*([0-9]{1,2})\s*[\/\-\.।]\s*([0-9]{2})(?!\d)", trans)
    if m2:
        day, month, yy = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        year = 2000 + yy if yy <= 40 else 1900 + yy
        if 1 <= day <= 31 and 1 <= month <= 12:
            return f"{day:02d}/{month:02d}/{year}"
        return None
    for m_hi, m_num in HINDI_MONTH_MAP.items():
        m_word = re.search(rf"([0-9]{{1,2}})\s+{m_hi}\s+([0-9]{{4}})", trans)
        if m_word:
            day, year = int(m_word.group(1)), int(m_word.group(2))
            if 1 <= day <= 31 and 1900 <= year <= 2099:
                return f"{day:02d}/{m_num:02d}/{year}"
    return None


def format_inr_amount(amount_num: int) -> str:
    """Format integer amount using standard Indian numbering system (e.g. 15,00,000)."""
    s = str(amount_num)
    if len(s) <= 3:
        return s
    last_three = s[-3:]
    remaining = s[:-3]
    chunks = []
    while len(remaining) > 2:
        chunks.insert(0, remaining[-2:])
        remaining = remaining[:-2]
    if remaining:
        chunks.insert(0, remaining)
    return ",".join(chunks) + "," + last_three


def _extract_number_phrase_val(prefix: str) -> int:
    """Extract integer value from tokens immediately preceding a scale multiplier."""
    tokens = [w.strip(" ,.-()") for w in prefix.split() if w.strip(" ,.-()")]
    if not tokens:
        return 0
    if tokens[-1].isdigit():
        return int(tokens[-1])
    num_tokens = []
    for w in reversed(tokens):
        if w in HINDI_NUM_WORDS:
            num_tokens.insert(0, w)
        else:
            break
    if num_tokens:
        return sum(HINDI_NUM_WORDS[w] for w in num_tokens)
    return 0


def parse_hindi_amount(text: str) -> Optional[str]:
    """Parse amount expression in Hindi words or numbers (e.g. 'पन्द्रह लाख', '15,00,000', '75,000 रूपये')."""
    text_clean = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    
    # 1. Exact numeric rupees pattern (before or after currency word/symbol)
    m_num = re.search(r"(?:(?:रूपये|रू|रु|₹|rs\.?)\s*([0-9,.]+)|([0-9,.]+)\s*(?:/-\s*मात्र|/-|रूपये|रू|रु|₹|rs\.?))", text_clean, re.IGNORECASE)
    if m_num:
        raw = m_num.group(1) or m_num.group(2)
        raw_num = raw.replace(",", "").rstrip(".-/")
        if raw_num.isdigit() and int(raw_num) >= 5000:
            return format_inr_amount(int(raw_num))

    # 2. Hindi words pattern: [num] लाख
    m_lakh = re.search(r"([^\n0-9,.]+?|[0-9]+)\s*(?:लाख|लॉख)", text_clean)
    if m_lakh:
        prefix = m_lakh.group(1).strip()
        num_val = _extract_number_phrase_val(prefix)
        if num_val > 0:
            return format_inr_amount(num_val * 100000)

    # 3. Hindi words pattern: [num] करोड़
    m_crore = re.search(r"([^\n0-9,.]+?|[0-9]+)\s*करोड़", text_clean)
    if m_crore:
        prefix = m_crore.group(1).strip()
        num_val = _extract_number_phrase_val(prefix)
        if num_val > 0:
            return format_inr_amount(num_val * 10000000)

    # 4. Hindi words pattern: [num] हजार
    m_hazar = re.search(r"([^\n0-9,.]+?|[0-9]+)\s*(?:हजार|हज़ार)", text_clean)
    if m_hazar:
        prefix = m_hazar.group(1).strip()
        num_val = _extract_number_phrase_val(prefix)
        if num_val > 0:
            return format_inr_amount(num_val * 1000)

    return None


class PetitionParser:
    def __init__(self):
        pass

    def parse(
        self,
        full_text_by_page: List[Tuple[int, str]],
        source_file: str,
        embedded_text: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Parses OCR/text from pages and produces a PetitionRecord dictionary.
        """
        # 0. Cover Letter / Appointment Letter Corroboration (if present)
        cover_letter = self._extract_cover_letter(full_text_by_page)

        # 1. Case Details
        case_data = self._extract_case_details(full_text_by_page, cover_letter=cover_letter)

        # 2. Vehicle Details (using both embedded text and OCR)
        vehicle_data = self._extract_vehicle_details(full_text_by_page, embedded_text)
        if not vehicle_data.get("registration_number") and cover_letter and cover_letter.get("vehicle_reg"):
            vehicle_data["registration_number"] = cover_letter["vehicle_reg"]
            vehicle_data["source_page"] = cover_letter["page_num"]
            vehicle_data["source_evidence"] = f"Cover letter corroboration: {cover_letter.get('source_evidence', '')}"
            vehicle_data["confidence"] = 0.85

        # 3. Accident Details
        accident_data = self._extract_accident_details(full_text_by_page, cover_letter=cover_letter)

        # 4. Parties Details
        parties_data = self._extract_parties(full_text_by_page, cover_letter=cover_letter)

        # 5. Extraction Report & Overall Confidence
        extraction_report = self._build_report(
            source_file=source_file,
            case=case_data,
            vehicle=vehicle_data,
            accident=accident_data,
            parties=parties_data,
            cover_letter=cover_letter
        )

        return {
            "petition_record_version": "1.0",
            "source_file": source_file,
            "case": case_data,
            "parties": parties_data,
            "vehicle": vehicle_data,
            "accident": accident_data,
            "extraction_report": extraction_report
        }

    def _extract_cover_letter(self, pages: List[Tuple[int, str]]) -> Optional[Dict[str, Any]]:
        """
        Extracts supporting/corroborating fields from an insurance company
        appointment/cover letter page if present before the petition.
        """
        for p_num, p_text in pages[:2]:
            if re.search(r"प्रकरण\s*टाइटल|कंपनी\s*के\s*बचाव|नियुक्ति|अधिवक्ता\s*को\s*सुपुर्द", p_text):
                info: Dict[str, Any] = {"page_num": p_num, "detected": True}

                m_cn = re.search(r"प्रकरण\s*क्रमांक\s*[:\-–]?\s*([0-9]{1,5}\s*[\/\-]\s*[0-9]{2,4})", p_text)
                if m_cn:
                    info["case_number"] = m_cn.group(1).replace(" ", "").replace("-", "/")

                m_court = re.search(r"न्यायालय\s*[:\-–]?\s*([A-Za-z][A-Za-z\s]{1,30}?)(?:\s+पेशी|\s*$)", p_text, re.MULTILINE)
                if m_court:
                    loc = m_court.group(1).strip().title()
                    info["court_location"] = f"{loc}(MADHYA PRADESH)"

                m_title = re.search(r"प्रकरण\s*टाइटल\s*[:\-–]?\s*([^\n]+?)(?:\s+वाहन\s*क्रमांक|\s*$)", p_text, re.MULTILINE)
                if m_title:
                    title_raw = clean_text_line(m_title.group(1))
                    info["case_title"] = title_raw
                    parts = re.split(r"\s+[Xx×]\s+|\s+[Vv][Ss]\.?\s+", title_raw, maxsplit=1)
                    if len(parts) == 2:
                        info["claimant_hint"] = parts[0].strip()
                        info["opponent_hint"] = parts[1].strip()

                m_veh = re.search(r"वाहन\s*क्रमांक\s*[:\-–]?\s*([A-Z]{2}[-\s]?[0-9]{1,2}[-\s]?[A-Z]{1,3}[-\s]?[0-9]{3,4})", p_text, re.IGNORECASE)
                if m_veh:
                    raw_v = re.sub(r"\s+", "", m_veh.group(1).upper())
                    m_std = re.match(r"^([A-Z]{2})[-]?([0-9]{2})[-]?([A-Z]{1,3})[-]?([0-9]{3,4})$", raw_v)
                    info["vehicle_reg"] = f"{m_std.group(1)}-{m_std.group(2)}-{m_std.group(3)}-{m_std.group(4)}" if m_std else raw_v

                m_dt = re.search(r"दुर्घटना\s*दिनांक\s*[:\-–]?\s*([0-9०-९]{1,2}\s*[-\/\.]\s*[0-9०-९]{1,2}\s*[-\/\.]\s*[0-9०-९]{4})", p_text)
                if m_dt:
                    info["accident_date_raw"] = m_dt.group(1).strip()
                    norm_dt = normalize_date_str(m_dt.group(1))
                    if norm_dt:
                        info["accident_date"] = norm_dt

                info["source_evidence"] = m_title.group(0) if m_title else clean_text_line(p_text[:140])
                return info
        return None

    # -------------------------------------------------------------------------
    # Helper for finding evidence and page
    # -------------------------------------------------------------------------
    def _find_evidence(self, regex_pattern: str, pages: List[Tuple[int, str]]) -> Tuple[Optional[str], Optional[int], Optional[str]]:
        for p_num, p_text in pages:
            match = re.search(regex_pattern, p_text, re.IGNORECASE | re.MULTILINE)
            if match:
                val = match.group(1).strip() if match.groups() else match.group(0).strip()
                snippet = match.group(0).strip()
                return val, p_num, snippet
        return None, None, None

    # -------------------------------------------------------------------------
    # 1. Case Details
    # -------------------------------------------------------------------------
    def _extract_case_details(
        self,
        pages: List[Tuple[int, str]],
        cover_letter: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        case_info = {
            "case_number": None,
            "claim_number": None,
            "court_name": None,
            "court_location": None,
            "filing_date": None,
            "notice_issue_date": None,
            "next_hearing_date": None,
            "claim_amount_inr": None,
            "confidence": 0.0,
            "source_evidence": None,
            "source_page": None
        }

        # Court Name - broad match on court header line (including abbreviated अधि.)
        c_val, p_num, snip = self._find_evidence(
            r"((?:(?:न्यायालय|समक्ष|माननीय)[^\n]*\n\s*)?(?:माननीय[^\n]*\n\s*)?मोटर\s*दुर्घटना\s*दावा\s*(?:अधिकरण|अधि\.?)[^\n]*)",
            pages
        )
        if c_val:
            case_info["court_name"] = clean_text_line(c_val)
            case_info["source_page"] = p_num
            case_info["source_evidence"] = snip
            case_info["confidence"] = 0.95
            
            # Extract court location dynamically (Tribunal header -> Cover letter -> Verification स्थान -> Non-insurer headers)
            case_info["court_location"] = self._extract_court_location(c_val, pages, cover_letter=cover_letter)
        else:
            case_info["court_location"] = self._extract_court_location("", pages, cover_letter=cover_letter)

        # Case Number (strictly actual MACT case number, e.g. 384/26, 416/2026, Macc 363-2026; never blank dots/slashes, FIR, or date)
        cn_val = None
        for p_num, p_text in pages:
            p_trans = p_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
            m_cn = re.search(
                r"(?:MACC|MACT|एमएसीसी|दावा\s*प्रकरण|प्रकरण\s*क्र(?:मांक|\.|o|०)?|क्लेम\s*प्रकरण\s*क्र(?:मांक|\.|o|०)?)[\s\-:–]*([0-9]{1,5}\s*[\/\-]\s*[0-9]{2,4})",
                p_trans,
                re.IGNORECASE,
            )
            if m_cn:
                raw_cn = m_cn.group(1).replace(" ", "").replace("-", "/")
                parts = raw_cn.split("/")
                # Must have positive integer before slash (unassigned cases like /2026 or 0/2026 are excluded)
                if len(parts) == 2 and parts[0].isdigit() and int(parts[0]) > 0 and len(parts[1]) in [2, 4]:
                    cn_val = raw_cn
                    case_info["source_page"] = p_num
                    case_info["source_evidence"] = m_cn.group(0)
                    break
        case_info["case_number"] = cn_val
        if not case_info["case_number"] and cover_letter and cover_letter.get("case_number"):
            case_info["case_number"] = cover_letter["case_number"]
            case_info["source_page"] = cover_letter["page_num"]
            case_info["source_evidence"] = f"Cover letter: {cover_letter.get('source_evidence', '')}"
        if not case_info["court_location"] and cover_letter and cover_letter.get("court_location"):
            case_info["court_location"] = cover_letter["court_location"]
            if not case_info["confidence"]:
                case_info["confidence"] = 0.85

        # Insurance Claim Number (strictly distinct number, never policy number, FIR, or case number)
        case_info["claim_number"] = None
        for p_num, p_text in pages:
            m_clm = re.search(r"(?:क्लेम\s*(?:नंबर|नं0|नं\.|क्रमांक)|claim\s*(?:no\.?|number))[\s\-:–]*([A-Z0-9\/-]+)", p_text, re.IGNORECASE)
            if m_clm:
                cand = m_clm.group(1).strip()
                # Exclude pure statutory section numbers like 166, 140, 163A or claim amount numbers
                if not re.search(r"^[0-9,.]+$", cand) and not re.search(r"^(?:166|140|163A?)$", cand):
                    case_info["claim_number"] = cand
                    break

        # Filing Date (वाद प्रस्तुति दिनांक / वाद दिनांक / दिनांक near verification)
        fd_val, fd_p, fd_snip = self._find_evidence(
            r"(?:वाद\s*प्रस्तुति\s*दिनांक|वाद\s*दिनांक)\s*[:\-–]?\s*([^\n]+)",
            pages
        )
        if fd_val:
            fd_trans = fd_val.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
            m_fd = re.search(r"([0-9]{1,2})[^\n0-9]{1,4}([0-9]{1,2})[^\n0-9]{1,4}([0-9]{4})", fd_trans)
            if m_fd:
                d_day, d_month, d_year = int(m_fd.group(1)), int(m_fd.group(2)), m_fd.group(3)
                if 1 <= d_day <= 31 and 1 <= d_month <= 12:
                    case_info["filing_date"] = f"{d_day:02d}/{d_month:02d}/{d_year}"
        if not case_info["filing_date"]:
            fd_val, fd_p, fd_snip = self._find_evidence(
                r"दिनांक\s*[:\-–]?\s*([0-9]{1,2}\s*[\/\-.।]\s*[0-9]{1,2}\s*[\/\-.।]\s*[0-9]{4})\s*आवेदक",
                pages
            )
            if fd_val:
                raw_d = re.sub(r"\s+", "", fd_val).replace("।", "/").replace("-", "/").replace(".", "/")
                parts = raw_d.split("/")
                if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
                    d_day, d_month = int(parts[0]), int(parts[1])
                    if 1 <= d_day <= 31 and 1 <= d_month <= 12:
                        case_info["filing_date"] = f"{d_day:02d}/{d_month:02d}/{parts[2]}"

        # Court Notice Dates (if court notice page 1 exists)
        if len(pages) > 0 and re.search(r"नोटिस|सम्मन|NEXT\s*DATE", pages[0][1]):
            p1_text = pages[0][1]
            m_nd = re.search(r"(?:NEXT\s*DATE\s*[:\-]?\s*|तारीख\s*)([0-9]{2}[\-\s]+[0-9]{1,2}[\-\s]+[0-9]{4})", p1_text, re.IGNORECASE)
            if m_nd:
                raw_nd = re.sub(r"\s+", "", m_nd.group(1)).replace("-", "/")
                parts_nd = raw_nd.split("/")
                if len(parts_nd) == 3 and parts_nd[0].isdigit() and parts_nd[1].isdigit():
                    d_day, d_month = int(parts_nd[0]), int(parts_nd[1])
                    if 1 <= d_day <= 31 and 1 <= d_month <= 12:
                        case_info["next_hearing_date"] = f"{d_day:02d}/{d_month:02d}/{parts_nd[2]}"
            m_id = re.search(r"तारीख\s*([0-9]{1,2}[\-\/][0-9]{1,2}[\-\/][0-9]{4})\s*को\s*मेरे\s*हस्ताक्षर", p1_text)
            if m_id:
                raw_id = m_id.group(1).replace("-", "/")
                parts_id = raw_id.split("/")
                if len(parts_id) == 3 and parts_id[0].isdigit() and parts_id[1].isdigit():
                    d_day, d_month = int(parts_id[0]), int(parts_id[1])
                    if 1 <= d_day <= 31 and 1 <= d_month <= 12:
                        case_info["notice_issue_date"] = f"{d_day:02d}/{d_month:02d}/{parts_id[2]}"

        # Claim Amount (numeric or words parsed dynamically across pages)
        full_text = "\n".join(p[1] for p in pages)
        # Check standard claim clauses (e.g. Item 20 / Item 22 / claim prayer)
        amt_parsed = None
        for p_num, p_text in pages:
            for pat in [
                r"(?:कुल\s*)?(?:क्षतिपूर्ति|क्षतिधन|प्रतिकर|दावा|मुआवजा)\s*(?:की\s*)?राशि[^\n:]*[:\-–]?\s*([^\n]+)",
                r"अक्षरी\s*[:\-–]?\s*([^\n]+)",
                r"(?:मुआवजा|दावा)\s*राशि[^\n:]*[:\-–]?\s*([^\n]+)"
            ]:
                m_amt = re.search(pat, p_text)
                if m_amt:
                    cand_str = m_amt.group(1).strip()
                    amt_parsed = parse_hindi_amount(cand_str)
                    if amt_parsed:
                        break
            if amt_parsed:
                break
        
        if not amt_parsed:
            amt_parsed = parse_hindi_amount(full_text)

        case_info["claim_amount_inr"] = amt_parsed
        return case_info

    def _extract_court_location(
        self,
        court_name: str,
        pages: List[Tuple[int, str]],
        cover_letter: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Extracts court location strictly from Tribunal header, cover letter,
        or verification स्थान: footer — never from the insurer's office address block.
        """
        def _match_loc_in_text(txt: str) -> Optional[str]:
            if not txt:
                return None
            for sub_hi, (sub_en, dist_en) in MP_SUBDIVISIONS.items():
                if re.search(rf"(?<![\u0900-\u097F]){re.escape(sub_hi)}(?![\u0900-\u097F])", txt):
                    return f"{sub_en}, {dist_en}(MADHYA PRADESH)"
            for dist_hi, dist_en in MP_DISTRICT_MAP.items():
                if re.search(rf"(?<![\u0900-\u097F]){re.escape(dist_hi)}(?![\u0900-\u097F])", txt) or re.search(rf"जिला[\s\-:]*{re.escape(dist_hi)}(?![\u0900-\u097F])", txt):
                    return f"{dist_en}(MADHYA PRADESH)"
            return None

        # 1. Check Tribunal header line directly
        loc = _match_loc_in_text(court_name)
        if loc:
            return loc

        # 2. Check cover letter न्यायालय: <COURT>
        if cover_letter and cover_letter.get("court_location"):
            return cover_letter["court_location"]

        # 3. Check verification footer "स्थान: <City>" across pages
        for _, p_text in pages:
            m_sthan = re.search(r"स्थान\s*[:\-–]?\s*([^\n,()]+)", p_text)
            if m_sthan:
                loc = _match_loc_in_text(m_sthan.group(1))
                if loc:
                    return loc

        # 4. Check non-insurer lines in first 3 pages
        ins_addr_filter = re.compile(r"बीमा|इंश्योरेंस|इन्श्योरेंस|इंश्यूरेन्स|insurance|assurance|ब्रांच|शाखा|हब|रेसकोर्स|कॉर्मस|कोर्मस|मंजिल", re.IGNORECASE)
        safe_lines = []
        for _, p_text in pages[:3]:
            for line in p_text[:900].splitlines():
                if not ins_addr_filter.search(line):
                    safe_lines.append(line)
        safe_text = "\n".join(safe_lines)

        loc = _match_loc_in_text(safe_text)
        if loc:
            return loc

        # 5. Dynamic regex for any district pattern in safe header lines
        m_dist = re.search(r"जिला[\s\-:]*([^\s,.\n()]+)", safe_text)
        if m_dist:
            dist_cand = m_dist.group(1).strip()
            if dist_cand in MP_DISTRICT_MAP:
                return f"{MP_DISTRICT_MAP[dist_cand]}(MADHYA PRADESH)"
            dist_en = transliterate_word(dist_cand)
            if dist_en and len(dist_en) > 2:
                return f"{dist_en}(MADHYA PRADESH)"

        return None

    # -------------------------------------------------------------------------
    # 2. Vehicle Details
    # -------------------------------------------------------------------------
    def _extract_vehicle_details(
        self,
        pages: List[Tuple[int, str]],
        embedded_text: Optional[str] = None
    ) -> Dict[str, Any]:
        vehicle_info = {
            "registration_number": None,
            "vehicle_type": None,
            "confidence": 0.0,
            "raw_candidates": [],
            "source_evidence": None,
            "source_page": None,
            "review_flag": False
        }

        # Multi-page evidence collection for registration number (English + Devanagari phonetic)
        candidates = []
        reg_pattern = r"(?:क्रमांक|क्रं0|क्र०|नं0|नं\.|क्र\.|वाहन|नंबर|no\.?)[\s\-:–]*([A-Z0-9\-\/\s]{5,18})"
        eng_inline_pat = r"\b((?:MP|RJ|MH|GJ|UP|CG|DL|HR|PB|KA|TN|AP|TS|BR|WB|OD|UK)[\s\-\.\/]*[0-9OS]{1,2}[\s\-\.\/]*[A-Z]{1,3}[\s\-\.\/]*[0-9]{3,4})\b"
        hi_veh_pat = r"((?:एम\.?\s*पी\.?|म\.?\s*प्र\.?|आर\.?\s*जे\.?|एम\.?\s*एच\.?|जी\.?\s*जे\.?|यू\.?\s*पी\.?|सी\.?\s*जी\.?)\s*[-\s\/.]*[0-9०-९]{1,2}\s*[-\s\/.]*[\u0900-\u097FA-Za-z.\s]{1,24}?[-\s\/.]*[0-9०-९]{3,4})"

        # Check embedded text first if available
        if embedded_text:
            m = re.search(eng_inline_pat, embedded_text, re.IGNORECASE)
            if m:
                clean_reg = re.sub(r"[\s\/]+", "-", m.group(1).upper().strip())
                candidates.append((0, clean_reg, m.group(0)))

        for p_num, p_text in pages:
            for m in re.finditer(reg_pattern, p_text, re.IGNORECASE):
                cand = m.group(1).strip()
                if "MP" in cand.upper() or re.search(r"^[A-Z]{2}", cand):
                    norm = re.sub(r"[\s\/]+", "", cand).upper()
                    if len(norm) >= 7 and any(c.isdigit() for c in norm):
                        candidates.append((p_num, norm, m.group(0)))

            for m in re.finditer(eng_inline_pat, p_text, re.IGNORECASE):
                norm = re.sub(r"[\s\.\/]+", "", m.group(1)).upper()
                if len(norm) >= 7:
                    candidates.append((p_num, norm, m.group(0)))

            # Devanagari / mixed vehicle registration (e.g. एम.पी.-43/जेड.एच.-6039 or एमपी 09 सी.डब्ल्यू. 1234)
            p_trans = p_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
            for m in re.finditer(hi_veh_pat, p_trans):
                raw_hi = m.group(1).strip()
                m_parts = re.match(
                    r"^(एम\.?\s*पी\.?|म\.?\s*प्र\.?|आर\.?\s*जे\.?|एम\.?\s*एच\.?|जी\.?\s*जे\.?|यू\.?\s*पी\.?|सी\.?\s*जी\.?)\s*[-\s\/.]*([0-9]{1,2})\s*[-\s\/.]*([\u0900-\u097FA-Za-z.\s]+?)[-\s\/.]*([0-9]{3,4})$",
                    raw_hi,
                )
                if m_parts:
                    st_key = re.sub(r"[\s.]+", "", m_parts.group(1))
                    st_code = HINDI_STATE_PREFIX_MAP.get(st_key, "MP")
                    rto = m_parts.group(2).zfill(2)
                    series = hindi_letters_to_latin(m_parts.group(3))
                    num = m_parts.group(4)
                    if 1 <= len(series) <= 3:
                        norm = f"{st_code}-{rto}-{series}-{num}"
                        candidates.append((p_num, norm, raw_hi))

        if candidates:
            # Check for ambiguity across pages
            first_cand = candidates[0]
            raw_candidates_list = [c[1] for c in candidates]
            
            # Format candidate if standard pattern: XX-00-XX-0000 (fixing O->0, I->1, S->5 in digit slots)
            m_mp = re.search(
                r"([A-Z]{2})[\s\-\.]*([0-9OS]{1,2})[\s\-\.]*([A-Z]{1,3})[\s\-\.]*([0-9IOS]{3,4})",
                first_cand[1],
                re.IGNORECASE,
            )
            if m_mp:
                st_code = m_mp.group(1).upper()
                rto = m_mp.group(2).upper().replace("O", "0").replace("S", "5").zfill(2)
                series = m_mp.group(3).upper()
                num = m_mp.group(4).upper().replace("O", "0").replace("I", "1").replace("S", "5")
                # Fix 3-char series ending in I/L/O followed by 3 digits (e.g. CWI-823 -> CW-1823)
                if len(series) == 3 and len(num) == 3 and series[-1] in {"I", "L", "O", "S"}:
                    lead_digit = {"I": "1", "L": "1", "O": "0", "S": "5"}[series[-1]]
                    series = series[:-1]
                    num = lead_digit + num
                
                # Cross-document conflict detection: detect distinct valid complete RTO readings
                valid_rtos = set()
                pat_valid = r"[A-Z]{2}[\s\-\.]*([0-9]{2})[\s\-\.]*[A-Z]{1,3}[\s\-\.]*[0-9]{3,4}"
                for c_cand in candidates:
                    norm_cand = c_cand[1].upper()
                    m_valid = re.search(pat_valid, norm_cand)
                    if m_valid:
                        valid_rtos.add(m_valid.group(1))

                is_ambiguous = len(valid_rtos) > 1
                
                formatted_reg = f"{st_code}-{rto}-{series}-{num}"
                vehicle_info["registration_number"] = formatted_reg
                vehicle_info["raw_candidates"] = raw_candidates_list
                vehicle_info["confidence"] = 0.85 if is_ambiguous else 0.95
                vehicle_info["review_flag"] = is_ambiguous
                vehicle_info["source_page"] = first_cand[0]
                vehicle_info["source_evidence"] = first_cand[2]
                if is_ambiguous:
                    vehicle_info["notes"] = (
                        f"Conflicting raw OCR readings detected across pages: {', '.join(raw_candidates_list)}. "
                        "Preserved raw candidates and marked for human review without automatic assumption."
                    )
            else:
                vehicle_info["registration_number"] = first_cand[1]
                vehicle_info["raw_candidates"] = raw_candidates_list
                vehicle_info["confidence"] = 0.85
                vehicle_info["review_flag"] = True
                vehicle_info["source_page"] = first_cand[0]
                vehicle_info["source_evidence"] = first_cand[2]

        # Vehicle Type
        full_text = "\n".join(p[1] for p in pages)
        if re.search(r"मोटर\s*सायकल|मोटरसाइकिल|मोटरसायकल|दो\s*पहिया", full_text):
            vehicle_info["vehicle_type"] = "मोटर सायकल (Two Wheeler)"
        elif re.search(r"वाहन\s*बस|बस\s*क्रमांक|यात्री\s*बस", full_text):
            vehicle_info["vehicle_type"] = "बस (Heavy Passenger Vehicle)"
        elif re.search(r"ट्रक|डम्पर|ट्राला|लोडिंग", full_text):
            vehicle_info["vehicle_type"] = "ट्रक / लोडिंग (Goods Vehicle)"
        elif re.search(r"कार|मारुति|जीप|टैक्सी|ऑटो|रिक्शा", full_text):
            vehicle_info["vehicle_type"] = "कार / चौपहिया (Light Motor Vehicle)"
        elif re.search(r"ट्रैक्टर|ट्राली", full_text):
            vehicle_info["vehicle_type"] = "ट्रैक्टर / कृषि वाहन (Tractor)"

        return vehicle_info

    # -------------------------------------------------------------------------
    # 3. Accident Details
    # -------------------------------------------------------------------------
    def _extract_accident_details(
        self,
        pages: List[Tuple[int, str]],
        cover_letter: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        accident_info = {
            "date": None,
            "time": None,
            "location": None,
            "police_station": None,
            "crime_number": None,
            "confidence": 0.0,
            "source_evidence": None,
            "source_page": None
        }

        # Date: support DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY, and Hindi month names
        # Priority 1: explicit दुर्घटना/घटना + दिनांक/तिथि/तारीख or Item 08 (across up to 2 lines)
        hindi_months_re = "|".join(HINDI_MONTH_MAP.keys())
        date_val_re = rf"([0-9०-९]{{1,2}}\s*[\/\-\.]\s*[0-9०-९]{{1,2}}\s*[\/\-\.]\s*[0-9०-९]{{2,4}}|[0-9०-९]{{1,2}}\s+(?:{hindi_months_re})\s+[0-9०-९]{{4}})"
        date_pattern = rf"(?:दुर्घटना|घटना)[\s\S]{{0,70}}?(?:दिनांक|दिनॉक|तिथि|तारीख)[^\n0-9]{{0,25}}?{date_val_re}"
        for p_num, p_text in pages:
            m = re.search(date_pattern, p_text)
            if m:
                norm_d = normalize_date_str(m.group(1))
                if norm_d:
                    accident_info["date"] = norm_d
                    accident_info["source_page"] = p_num
                    accident_info["source_evidence"] = clean_text_line(m.group(0))[:140]
                    accident_info["confidence"] = 0.95
                    break

        # Priority 2: narrative date in petition body (e.g. "दिनांक 14.12.2025 को ..." or "14 दिसम्बर 2025 को")
        if not accident_info["date"]:
            narr_pattern = rf"(?:दिनांक|दिनॉक)?\s*[:\-–]?\s*{date_val_re}\s*(?:को|कौ|के)"
            for p_num, p_text in pages:
                if re.search(r"प्रकरण\s*टाइटल|नोटिस\s*[\/\\]\s*सम्मन|मेरे\s*हस्ताक्षर|वाद\s*प्रस्तुति|वाद\s*दिनांक", p_text):
                    continue
                m = re.search(narr_pattern, p_text)
                if m:
                    norm_d = normalize_date_str(m.group(1))
                    if norm_d:
                        accident_info["date"] = norm_d
                        accident_info["source_page"] = p_num
                        accident_info["source_evidence"] = m.group(0)
                        accident_info["confidence"] = 0.90
                        break

        # Priority 3: cover letter corroboration fallback
        if not accident_info["date"] and cover_letter and cover_letter.get("accident_date"):
            accident_info["date"] = cover_letter["accident_date"]
            accident_info["source_page"] = cover_letter.get("page_num")
            accident_info["source_evidence"] = f"Cover letter: {cover_letter.get('accident_date_raw', '')}"
            accident_info["confidence"] = 0.85

        # Time
        time_pattern = r"((?:शाम|सुबह|दोपहर|रात)\s*(?:के\s*)?[0-9]{1,2}(?:[\.:][0-9]{2})?\s*बजे)"
        for p_num, p_text in pages:
            m = re.search(time_pattern, p_text)
            if m:
                accident_info["time"] = m.group(1).strip()
                break

        # Location: generalized landmark / road / village regex
        loc_pattern = r"(?:स्थान का विवरण|घटनास्थल|घटना\s*स्थल|स्थान|सामने)[\s\-:–]*([^\n]+?(?:रोड|मार्ग|सामने|शॉप|पास|चौराहा|तिराहा|पुलिया|ग्राम|तहसील|थाना)[^\n]*)"
        for p_num, p_text in pages:
            m = re.search(loc_pattern, p_text)
            if m:
                loc_cand = clean_text_line(m.group(1))
                loc_cand = re.sub(r"^.*?दिनांक[^\n]*?बजे\s*", "", loc_cand)
                loc_cand = re.sub(r"में\s*दिनांक.*", "", loc_cand)
                loc_cand = re.sub(r"उक्त\s*दुर्घटना.*$", "", loc_cand).strip(" :,.–-")
                if len(loc_cand) > 3:
                    accident_info["location"] = loc_cand
                    break

        # Police Station (Item 09/12 or narrative, including line-wrapped 'पुलिस थाना\nरानापुर में')
        ps_pattern = r"(?:पुलिस\s*थाना|पु\.?\s*था\.?|(?<![\u0900-\u097F])थाना)\s*[:\-–]?\s*([^\n,()]+?)(?=\s*(?:,|पर\s*अपराध|में\s*अपराध|में\s*दर्ज|तह\.?|जिला|अर्बन|\d|$))"
        for p_num, p_text in pages:
            m = re.search(ps_pattern, p_text)
            if m:
                ps_clean = clean_text_line(m.group(1)).strip(" :,-.")
                ps_clean = re.sub(r"^(?:का\s*विवरण|की\s*रिपोर्ट)\s*[-–]?\s*", "", ps_clean).strip()
                if ps_clean and len(ps_clean) >= 2 and not re.search(r"का\s*नाम|व\s*पता|लागू\s*नहीं|का\s*विवरण", ps_clean):
                    accident_info["police_station"] = ps_clean
                    break
        if not accident_info["police_station"]:
            ps_wrap = r"पुलिस\s*थाना\s*\n\s*([^\s,.\n()]+(?:\s+[^\s,.\n()]+)?)\s+(?:में|पर)"
            for p_num, p_text in pages:
                m = re.search(ps_wrap, p_text)
                if m:
                    ps_clean = clean_text_line(m.group(1)).strip(" :,-.")
                    if ps_clean and len(ps_clean) >= 2 and not re.search(r"का\s*नाम|व\s*पता|लागू\s*नहीं", ps_clean):
                        accident_info["police_station"] = ps_clean
                        break

        # Crime / FIR Number (supports Devanagari digits and अ.क्र. / अपराध क्र.)
        crime_pattern = r"(?:अपराध\s*(?:पंजीयन\s*)?(?:क्रमांक|क्रं0|क्र०|क्र\.|नं0|नं\.|संख्या|no\.?)|प्रथम\s*सूचना\s*रिपोर्ट\s*(?:क्रमांक|क्रं0|क्र०|क्र\.|नं0|नं\.|no\.?)|(?:अ\.?\s*क्र\.?|अप\.?\s*क्र\.?|क्राइम\s*नं0?|FIR\s*No\.?))[\s\-:–]*([0-9०-९]{1,5}\s*[\/\-]\s*[0-9०-९]{2,4})"
        for p_num, p_text in pages:
            p_trans = p_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
            m = re.search(crime_pattern, p_trans, re.IGNORECASE)
            if m:
                accident_info["crime_number"] = m.group(1).replace(" ", "").replace("-", "/")
                break

        return accident_info

    # -------------------------------------------------------------------------
    # 4. Parties Details
    # -------------------------------------------------------------------------
    def _extract_parties(
        self,
        pages: List[Tuple[int, str]],
        cover_letter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        parties = []

        # Structural title-block page detection:
        # Find the page that contains a standalone party separator line (विरूद्ध / विरुद्ध / बनाम / VS)
        # preferably alongside a Court Header (न्यायालय / अधिकरण / ट्रिब्यूनल),
        # preferring main petition pages over affidavit/verification pages.
        standalone_sep_pattern = r"^\s*(?:[-._/\\]*\s*)?(?:विरूद्ध|विरुद्ध|विरूद्व|विरुद्व|विरूद|बनाम|VS\.?)(?:\s*[-._/\\:=]*)?\s*$"
        sep_pattern = r"(?:\n\s*(?://\s*)?(?:विरूद्ध|विरुद्ध|विरूद्व|विरुद्व|विरूद|बनाम)(?:\s*//)?\s*\n|\b(?:विरूद्ध|विरुद्ध|विरूद्व|विरुद्व|विरूद|बनाम)\b|(?:^|\s)//\s*(?:विरूद्ध|विरुद्ध|विरूद्व|विरुद्व|बनाम)\s*//|\bVS\.?\b)"
        court_pattern = r"न्यायालय|मोटर\s*दुर्घटना|अधिकरण|ट्रिब्यूनल"
        affidavit_pattern = r"शपथ\s*पत्र|शपथपत्र|शपथपूर्वक|सत्यापन"
        summons_pattern = r"प्रकरण\s*टाइटल|नोटिस\s*[\/\\]\s*सम्मन|विवाद्यकों\s*के\s*स्थिरीकरण|आदेश\s*5\s*के\s*नियम|प्रेषिती\s*[-–]|NEXT\s*DATE"

        title_page_idx = None
        # Priority 1: Non-affidavit, non-summons page with court header + standalone separator line
        for idx, (_, p_text) in enumerate(pages):
            if len(p_text.strip()) < 30 or re.search(affidavit_pattern, p_text) or re.search(summons_pattern, p_text, re.IGNORECASE):
                continue
            if re.search(standalone_sep_pattern, p_text, re.IGNORECASE | re.MULTILINE) and re.search(court_pattern, p_text):
                title_page_idx = idx
                break
        # Priority 2: Non-affidavit, non-summons page with standalone separator line
        if title_page_idx is None:
            for idx, (_, p_text) in enumerate(pages):
                if len(p_text.strip()) < 30 or re.search(affidavit_pattern, p_text) or re.search(summons_pattern, p_text, re.IGNORECASE):
                    continue
                if re.search(standalone_sep_pattern, p_text, re.IGNORECASE | re.MULTILINE):
                    title_page_idx = idx
                    break
        # Priority 3: Non-affidavit, non-summons page with full MACT Court Header
        if title_page_idx is None:
            for idx, (_, p_text) in enumerate(pages):
                if len(p_text.strip()) < 30:
                    continue
                if re.search(summons_pattern, p_text, re.IGNORECASE) or re.search(affidavit_pattern, p_text):
                    continue
                if re.search(r"मोटर\s*दुर्घटना\s*दावा\s*अधिकरण|मोटर\s*एक्सीडे[टं]", p_text):
                    title_page_idx = idx
                    break
        # Priority 4: Affidavit page with standalone separator + court header (if main title page was unreadable)
        if title_page_idx is None:
            for idx, (_, p_text) in enumerate(pages):
                if len(p_text.strip()) < 30:
                    continue
                if re.search(standalone_sep_pattern, p_text, re.IGNORECASE | re.MULTILINE) and re.search(court_pattern, p_text):
                    title_page_idx = idx
                    break
        # Priority 5: First non-blank, non-cover-letter, non-summons page
        if title_page_idx is None:
            for idx, (_, p_text) in enumerate(pages):
                if len(p_text.strip()) < 30:
                    continue
                if re.search(summons_pattern, p_text, re.IGNORECASE):
                    continue
                title_page_idx = idx
                break
        if title_page_idx is None:
            title_page_idx = 0

        title_page_num = pages[title_page_idx][0] if pages else 1
        title_page_text = pages[title_page_idx][1] if pages else ""

        # Split at party separator (or fallback to प्रार्थी/आवेदक/प्रार्थीगण line if stamp/OCR hid विरूद्ध)
        viruddh_split = re.split(sep_pattern, title_page_text, maxsplit=1, flags=re.IGNORECASE)
        if len(viruddh_split) > 1:
            raw_above, raw_below = viruddh_split[0], viruddh_split[1]
        else:
            label_split = re.split(r"(?:[-—.]{2,}\s*[:;]*\s*|^\s*)(?:प्रार्थीगण|प्रार्थगण|आवेदकगण|प्रार्थीया|प्रार्थी|आवेदक|ग्रार्थी)\s*$", title_page_text, maxsplit=1, flags=re.MULTILINE)
            if len(label_split) > 1:
                raw_above, raw_below = label_split[0], label_split[1]
            else:
                raw_above, raw_below = title_page_text, title_page_text

        # Trim Court Header lines from top of Claimant block if present
        court_m = re.search(r"^(.*?(?:न्यायालय|मोटर\s*दुर्घटना\s*दावा\s*अधिकरण|ट्रिब्यूनल)[^\n]*\n)", raw_above, re.DOTALL)
        claimant_section = raw_above[court_m.end():] if court_m else raw_above
        if not claimant_section.strip():
            claimant_section = raw_above

        # If Opponents block spills onto top of next page (no body-start or insurer marker yet), append pre-body top of next page
        body_start_re = r"\n\s*(?:मान्यवर\s*महोदय|माननीय\s*(?:महोदय|न्यायालय)|आवेदन\s*पत्र|आवेदन-पत्र|प्रार्थना\s*पत्र|प्रार्थना-पत्र|क्लेम\s*आवेदन|दावा\s*अंतर्गत|सत्यापन|प्रमाणिकरण|शपथ\s*पत्र|शपथपत्र|आहत\s*व्यक्ति\s*का\s*नाम|हम\s*प्रार्थ)"
        body_start_m = re.search(body_start_re, raw_below)
        if not body_start_m and (title_page_idx + 1) < len(pages) and not re.search(r"विपक्षीगण|अनावेदकगण|प्रतिप्रार्थीगण", raw_below):
            next_txt = pages[title_page_idx + 1][1]
            next_body = re.search(body_start_re, next_txt)
            spill = next_txt[:next_body.start()] if next_body else next_txt[:1000]
            raw_below = raw_below + "\n" + spill
            body_start_m = re.search(body_start_re, raw_below)
        opponents_section = raw_below[:body_start_m.start()] if body_start_m else raw_below

        full_doc = "\n".join(p[1] for p in pages)

        # 4a. Claimant / Applicant (प्रार्थी / आवेदक / प्रार्थीगण)
        claimant = self._extract_claimant(claimant_section, page_num=title_page_num, full_doc=full_doc)
        if not claimant and raw_above != claimant_section:
            claimant = self._extract_claimant(raw_above, page_num=title_page_num, full_doc=full_doc)
        if claimant:
            if cover_letter and cover_letter.get("claimant_hint"):
                claimant["cover_letter_hint"] = cover_letter["claimant_hint"]
            parties.append(claimant)

        # 4b. Injured / Deceased Person from Statutory Items 01 & 02 (kept separate from Claimant)
        is_fatal = bool(re.search(r"मृतक|मृत\s*व्यक्ति|मृत्यु|फौत|कालकवलित|वारिसान|\bdeath\b", full_doc, re.IGNORECASE))
        m_item01 = re.search(
            r"(?:0?1[.\-–)\s]+)?(?:घायल|आहत|मृतक|मृत|क्षतिग्रस्त)\s*(?:व्यक्ति)?\s*का\s*(?:पूरा\s*)?नाम(?:\s*(?:व|और)\s*(?:पिता|पति)\s*का\s*नाम)?\s*[:\-–>;|_]*\s*([^\n]+)",
            full_doc,
        )
        m_item02 = re.search(
            r"(?:0?2[.\-–)\s]+)?(?:घायल|आहत|मृतक|मृत|क्षतिग्रस्त)\s*(?:व्यक्ति)?\s*के\s*(पिता|पित्ता|पिंता|पति|बेवा)\s*का\s*नाम\s*[:\-–>;|_]*\s*([^\n]+)",
            full_doc,
        )

        item01_name = None
        item01_evidence = None
        if m_item01:
            raw_01 = strip_party_form_labels(m_item01.group(1)).split(",")[0].strip(" ,.-:>;|_")
            raw_01 = re.sub(r"\s+(?:आयु|उम्र|जाति|निवासी).*$", "", raw_01).strip()
            if (
                raw_01
                and len(raw_01) > 2
                and raw_01 not in {"व", "एवं", "तथा", "और", "अन्य", "पिता का नाम", "पति का नाम", "नाम"}
                and not is_affidavit_boilerplate(raw_01)
                and not re.search(r"लागू\s*नहीं|अनुसार|प्रार्थी\s*स्वयं|आवेदक\s*स्वयं|विशिष्टियाँ|निम्नानुसार|आवश्यक|संबंध\s*में", raw_01)
            ):
                if re.search(r"\s+(?:पिता|पित्ता|पिंता|पति|बेवा)\s+", raw_01):
                    item01_name = raw_01
                elif m_item02:
                    rel_02 = m_item02.group(1)
                    raw_02 = strip_party_form_labels(m_item02.group(2)).split(",")[0].strip(" ,.-:>;")
                    raw_02 = re.sub(r"\s+(?:आयु|उम्र|जाति|निवासी).*$", "", raw_02).strip()
                    if raw_02 and len(raw_02) > 2 and not re.search(r"लागू\s*नहीं|अनुसार", raw_02):
                        item01_name = combine_item01_item02_names(raw_01, rel_02, raw_02)
                    else:
                        item01_name = raw_01
                else:
                    item01_name = raw_01
                item01_evidence = m_item01.group(0) + (f" | {m_item02.group(0)}" if m_item02 else "")

        injured_is_self_explicit = bool(
            re.search(r"प्रार्थी\s*स्वयं(?:\s*घायल)?|स्वयं\s*घायल|दावा\s*बाबद\s*स्वयं|आवेदक\s*स्वयं(?:\s*घायल)?|नियोजन\s*का\s*वर्णन\s*[:\-–>]*\s*स्वयं", full_doc)
        )
        clm_first_tok = claimant["name_hindi"].split()[0] if (claimant and claimant.get("name_hindi")) else ""
        clm_prefix = clm_first_tok[:2] if len(clm_first_tok) >= 2 else clm_first_tok
        same_by_name = bool(item01_name and clm_first_tok and (clm_first_tok in item01_name or (clm_prefix and clm_prefix in item01_name)))
        if item01_name and clm_first_tok and not same_by_name:
            injured_is_self = False
        else:
            injured_is_self = (not is_fatal) and (injured_is_self_explicit or same_by_name)

        if item01_name:
            item01_name, inj_latin_noise = sanitize_hindi_party_name(item01_name)
            # Prefer Items 01-02 for injured_person; fall back to claimant only when Items 01-02 lack father/husband
            final_inj_name = item01_name
            if injured_is_self and claimant and not re.search(r"\s+(?:पिता|पति|बेवा)\s+", item01_name):
                final_inj_name = claimant["name_hindi"]
            parties.append({
                "role": "injured_person",
                "name_hindi": final_inj_name,
                "name_english": transliterate_hindi_name(final_inj_name),
                "injury_type": "death" if is_fatal else "injury",
                "is_same_as_claimant": injured_is_self,
                "confidence": 0.80 if inj_latin_noise else (0.95 if m_item02 or re.search(r"\s+(?:पिता|पति|बेवा)\s+", final_inj_name) else 0.90),
                "review_flag": inj_latin_noise,
                "had_latin_noise": inj_latin_noise,
                "source_page": title_page_num,
                "source_evidence": item01_evidence or m_item01.group(0),
            })
        elif claimant and injured_is_self:
            parties.append({
                "role": "injured_person",
                "name_hindi": claimant["name_hindi"],
                "name_english": claimant["name_english"],
                "injury_type": "death" if is_fatal else "injury",
                "is_same_as_claimant": True,
                "confidence": 0.95,
                "review_flag": False,
                "source_page": title_page_num,
                "source_evidence": "प्रार्थी स्वयं घायल हैं (Claimant himself is injured)",
            })

        # 4c. Opponents (विपक्षीगण / प्रतिप्रार्थीगण / अनावेदकगण)
        opponents = self._extract_opponents(opponents_section, pages, title_page_num, claimant=claimant)
        parties.extend(opponents)

        return parties

    def _extract_claimant(self, section_text: str, page_num: int, full_doc: str = "") -> Optional[Dict[str, Any]]:
        """
        Extracts primary claimant details from the applicant title block.
        Supports:
        - Single claimant without explicit प्रार्थी/आवेदक label
        - Multi-claimant numbered list (1., 2., 3. ... प्रार्थीगण / आवेदकगण), extracting Entry #1
        - Preserving पिता vs पति without adding unsupported titles
        """
        lines = [l.strip() for l in section_text.split("\n") if l.strip()]

        # Count numbered claimant entries if multi-claimant block
        numbered_indices = [
            i for i, l in enumerate(lines)
            if re.match(r"^(?:0?[1-9]|[1-9][0-9])[.)]\s+|^\([0-9]{1,2}\)\s+", l)
        ]
        has_plural_label = bool(re.search(r"प्रार्थीगण|आवेदकगण|व\s*अन्य", section_text))
        claimant_count = len(numbered_indices) if len(numbered_indices) > 1 else (2 if has_plural_label else 1)
        has_co_claimants = (claimant_count > 1) or has_plural_label

        # If multi-claimant numbered list starting at Entry #1, prioritize Entry #1 lines first
        search_lines = lines
        if len(numbered_indices) >= 2 and re.match(r"^(?:0?1[.)]|\(0?1\))", lines[numbered_indices[0]]):
            start_i = numbered_indices[0]
            end_i = numbered_indices[1]
            search_lines = lines[start_i:end_i] + lines

        for line in search_lines:
            # Skip pure case-number / court-header / section lines
            if re.search(r"^(?:दावा\s*प्रकरण|प्रकरण\s*क्र|धारा\s*166|मोटर\s*यान)", line):
                continue
            m = re.search(
                r"([^\n0-9:,()]+?)\s+(पिता|पित्ता|पिंता|पति|बेवा)\s+([^\n,0-9]+?)(?:\s*,|\s+(?:जाति|जांति)\s+([^\n,0-9]+?)(?:\s*,|\s+आयु|\s+उम्र|\s+निवासी|\s*$)|\s+आयु|\s+उम्र|\s+निवासी|\s*$)",
                line
            )
            if m:
                raw_name = strip_party_form_labels(m.group(1).lstrip("._ 0123456789)-"))
                if not raw_name or is_affidavit_boilerplate(raw_name):
                    continue
                relation = m.group(2)
                father_or_husband = clean_text_line(m.group(3)).strip()
                caste = clean_text_line(m.group(4)).strip() if m.group(4) else None
                if caste:
                    full_hindi_name = f"{raw_name} {relation} {father_or_husband} जाति {caste}"
                else:
                    full_hindi_name = f"{raw_name} {relation} {father_or_husband}"
                full_hindi_name, clm_latin_noise = sanitize_hindi_party_name(full_hindi_name)
                if not full_hindi_name:
                    continue

                # Age
                clean_sec = section_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
                age_m = re.search(r"(?:आयु|उम्र)[\s\-:]*([0-9]{1,2})", clean_sec)
                age = int(age_m.group(1)) if age_m else None

                # Cross-check age with standard statutory questionnaire item or full document
                if full_doc:
                    clean_doc = full_doc.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
                    clause_m = re.search(r"(?:घायल|आहत|आवेदक|प्रार्थी)\s*(?:की|व्यक्ति\s*की)?\s*आयु\s*[:\-–]?\s*([0-9]{1,2})", clean_doc)
                    if clause_m:
                        clause_age = int(clause_m.group(1))
                        if age is None or age < 18 or (clean_doc.count(str(clause_age)) >= clean_doc.count(str(age))):
                            age = clause_age
                    elif age is None or age < 18:
                        m_narr = re.search(r"(?:पूर्व|आयु)\s*([0-9]{1,2})\s*साल\s*की\s*आयु", clean_doc)
                        if m_narr:
                            age = int(m_narr.group(1))

                # Address
                addr_m = re.search(r"(?:निवासी|पता)[\s\-:]*([^\n]+)", section_text)
                addr = clean_text_line(addr_m.group(1)) if addr_m else ""

                # City / District extracted dynamically without hardcoded assumptions
                dist_m = re.search(r"जिला[\s\-]*([^\s,.\n()]+)", section_text)
                if dist_m:
                    city_clean = dist_m.group(1).strip()
                    dist_en = MP_DISTRICT_MAP.get(city_clean, transliterate_word(city_clean))
                    addr2 = f"District - {dist_en} M.P."
                else:
                    found_dist = find_mp_district_in_text(section_text)
                    city_clean = found_dist or ""
                    addr2 = f"District - {found_dist} (M.P.)" if found_dist else ""

                return {
                    "role": "claimant",
                    "name_hindi": full_hindi_name,
                    "name_english": transliterate_hindi_name(full_hindi_name),
                    "age": age,
                    "address_line1": addr[:80] if addr else "",
                    "address_line2": addr2,
                    "city": city_clean,
                    "state": "Madhya Pradesh",
                    "claimant_count": claimant_count,
                    "has_co_claimants": has_co_claimants,
                    "co_claimants_suffix": "व अन्य" if has_co_claimants else None,
                    "confidence": 0.80 if clm_latin_noise else 0.95,
                    "review_flag": clm_latin_noise,
                    "had_latin_noise": clm_latin_noise,
                    "source_page": page_num,
                    "source_evidence": line
                }
        return None

    def _extract_opponents(
        self,
        section_text: str,
        pages: List[Tuple[int, str]],
        title_page_num: int = 1,
        claimant: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Extracts driver, vehicle owner, and insurer from opponents section.
        Supports varied opponent order, party counts, dual-role persons, and corporate owners.
        """
        opponents = []
        target_text = section_text if section_text.strip() else (pages[0][1] if pages else "")
        full_doc = target_text + "\n" + "\n".join(p[1] for p in pages)

        # Split opponents into blocks by numbering (including OCR variants 'i—', '।', '2-', '(2)') or opponent labels
        raw_blocks = re.split(
            r"\n(?=\s*(?:[0-9]{1,2}\s*[.)\-—]|\([0-9]{1,2}\)|0[1-9]\s*[.)\-—]|_\s*[0-9]{1,2}[.)]|[iI।]\s*[-—]+\s*|[।]\s+[\u0900-\u097F]|(?:अनावेदक|प्रतिप्रार्थी|विपक्षी)\s*(?:क्र\.|क्रमांक)?\s*[0-9]{1,2}))",
            target_text,
        )
        # Secondary split: if a single block contains two unnumbered people separated by a role/address line
        blocks: List[str] = []
        person_line_re = re.compile(r"^\s*[^\n0-9:,()\[\]]{2,45}\s+(?:पिता|पित्ता|पिंता|पति|बेवा)\s+[^\n,0-9]+")
        for rb in raw_blocks:
            sub_lines = rb.split("\n")
            cur_lines: List[str] = []
            seen_person = False
            for ln in sub_lines:
                if seen_person and person_line_re.match(ln) and any(
                    k in "\n".join(cur_lines) for k in ["निवासी", "पता", "ठिकाना", "चालक", "स्वामी", "मालिक", "जिला", "आयु", "उम्र"]
                ):
                    blocks.append("\n".join(cur_lines))
                    cur_lines = [ln]
                    seen_person = True
                else:
                    if person_line_re.match(ln):
                        seen_person = True
                    cur_lines.append(ln)
            if cur_lines:
                blocks.append("\n".join(cur_lines))

        # Check narrative for Opponent #1 vs #2 ownership/driving order
        narr_opp1_is_owner = bool(
            re.search(r"(?:विपक्षी|प्रतिप्रार्थी|अनावेदक)\s*(?:क्रमांक|क्र\.|क्रं0?|क्रमाक)\s*[-–]?\s*0?[1।]\s*(?:की\s*मालिकी|का\s*स्वामी|वाहन\s*स्वामी)", full_doc)
        )
        narr_opp2_is_driver = bool(
            re.search(r"(?:विपक्षी|प्रतिप्रार्थी|अनावेदक)\s*(?:क्रमांक|क्र\.|क्रं0?|क्रमाक)\s*[-–]?\s*0?2[^\n]{0,80}?(?:चला\s*रहा|चालक)", full_doc)
        )
        narr_opp2_is_owner = bool(
            re.search(r"(?:विपक्षी|प्रतिप्रार्थी|अनावेदक)\s*(?:क्रमांक|क्र\.|क्रं0?|क्रमाक)\s*[-–]?\s*0?2[^\n]{0,80}?(?:स्वामी|मालिक|मालिकी)", full_doc)
        )

        driver_party = None
        owner_party = None
        clm_first = claimant.get("name_hindi", "").split()[0] if (claimant and claimant.get("name_hindi")) else None

        non_insurer_idx = 0
        for b in blocks:
            b_clean = clean_text_line(b)
            if not b_clean or is_affidavit_boilerplate(b_clean):
                continue

            # Exclude claimant / applicant block if viruddh split was absent or ambiguous
            if clm_first and clm_first in b and not any(k in b for k in ["विपक्षी", "अनावेदक", "प्रतिप्रार्थी", "01)", "02)", "03)"]):
                continue

            has_combined_role = bool(
                re.search(r"(?:वाहन\s*)?चालक\s*(?:व|एवं|तथा|और|/|&)\s*(?:वाहन\s*)?(?:मालिक|स्वामी)", b)
                or re.search(r"(?:वाहन\s*)?(?:मालिक|स्वामी)\s*(?:व|एवं|तथा|और|/|&)\s*(?:वाहन\s*)?चालक", b)
                or (re.search(r"चालक", b) and re.search(r"मालिक|स्वामी", b))
            )
            has_driver_role = has_combined_role or any(k in b for k in ["वाहन चालक", "चालक", "ड्रायविंग", "ड्रायवर", "ड्राइवर", "द्वायवर", "ज़ाववर"])
            has_owner_role = has_combined_role or any(k in b for k in ["वाहन स्वामी", "वाहन मालिक", "पंजीकृत स्वामी", "रजिस्टर्ड मालिक", "मालिक", "स्वामी"])
            has_insurer_role = any(k in b for k in ["बीमा कम्पनी", "इन्श्योरेंस कम्पनी", "इंश्योरेंस कंपनी", "इंश्योरेन्स कम्पनी", "इंश्योरेन्स कंपनी", "बीमा कंपनी", "जनरल इंश्योरेन्स", "जनरल इन्श्योरेन्स", "जनरल इंश्योरेंस", "जनरल इश्सुरेस", "जनरल इंश्युरेंस", "जनरल इंश्युरेन्स", "insurance co", "godigit"])

            if has_insurer_role:
                continue

            has_dots = any(dot_pat in b for dot_pat in [".....", "----", "____", "लागू नहीं"]) or ("पता- ." in b)

            # Check if party has individual name details (supports पिता, पित्ता, पिंता, पति, बेवा)
            m = re.search(r"([^\n0-9:,()\[\]]+?)\s+(पिता|पित्ता|पिंता|पति|बेवा)\s+([^\n,0-9]+?)(?:\s*,|\s+जाति|\s+जांति|\s+आयु|\s+उम्र|\s+धंधा|\s+निवासी|\s+पता|\s*\(|\s*$)", b)

            # Check if party is a corporate / company owner (non-insurer)
            corp_m = None
            if not m:
                corp_m = re.search(
                    r"([^\n0-9()\[\]]{2,80}?(?:कम्पनी|कंपनी|कस्ट्रक्शन|कंस्ट्रक्शन|लॉजिस्टिक|ट्रांसपोर्ट|ट्रेवल्स|एन्टरप्राइजेज|इण्डस्ट्रीज|लिमिटेड)(?:\s+(?:लिमिटेड|कम्पनी|कंपनी|पीवीटी\.?\s*लिमिटेड))?)",
                    b,
                )

            # Multi-line Address and District extraction
            addr1, addr2 = extract_multiline_address(b, fallback_text=target_text)

            full_name = ""
            opp_latin_noise = False
            if m and not has_dots:
                raw_name = strip_party_form_labels(m.group(1).lstrip("._। iI0123456789)-—"))
                if raw_name and not is_affidavit_boilerplate(raw_name):
                    relation = m.group(2)
                    father = clean_text_line(m.group(3)).strip()
                    full_name, opp_latin_noise = sanitize_hindi_party_name(f"{raw_name} {relation} {father}")
            elif corp_m and not has_dots:
                raw_corp = strip_party_form_labels(corp_m.group(1).lstrip("._। iI0123456789)-—"))
                if raw_corp and len(raw_corp) > 3 and not is_affidavit_boilerplate(raw_corp):
                    full_name, opp_latin_noise = sanitize_hindi_party_name(raw_corp)

            if full_name:
                non_insurer_idx += 1
                is_opp_2 = bool(
                    re.search(r"^\s*(?:0?2)[.)\-—]|^\s*\(0?2\)|\b(?:विपक्षी|प्रतिप्रार्थी|अनावेदक)\s*(?:क्र\.|क्रमांक)?\s*0?2\b", b)
                    or non_insurer_idx == 2
                )

                # Dual role: driver and owner together
                if has_driver_role and has_owner_role:
                    if not driver_party:
                        driver_party = {
                            "role": "driver",
                            "name_hindi": full_name,
                            "name_english": transliterate_hindi_name(full_name),
                            "address_line1": addr1,
                            "address_line2": addr2,
                            "is_combined_driver_owner": True,
                            "is_same_as_owner": True,
                            "confidence": 0.80 if opp_latin_noise else 0.95,
                            "review_flag": opp_latin_noise,
                            "had_latin_noise": opp_latin_noise,
                            "source_page": title_page_num,
                            "source_evidence": clean_text_line(b[:120])
                        }
                    if not owner_party:
                        owner_party = {
                            "role": "vehicle_owner",
                            "name_hindi": full_name,
                            "name_english": transliterate_hindi_name(full_name),
                            "address_line1": addr1,
                            "address_line2": addr2,
                            "is_combined_driver_owner": True,
                            "is_same_as_driver": True,
                            "confidence": 0.80 if opp_latin_noise else 0.95,
                            "review_flag": opp_latin_noise,
                            "had_latin_noise": opp_latin_noise,
                            "source_page": title_page_num,
                            "source_evidence": clean_text_line(b[:120])
                        }
                elif (corp_m or (non_insurer_idx == 1 and narr_opp1_is_owner and not has_driver_role)) and not owner_party:
                    owner_party = {
                        "role": "vehicle_owner",
                        "name_hindi": full_name,
                        "name_english": transliterate_hindi_name(full_name),
                        "address_line1": addr1,
                        "address_line2": addr2,
                        "confidence": 0.80 if opp_latin_noise else 0.95,
                        "review_flag": opp_latin_noise,
                        "had_latin_noise": opp_latin_noise,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:120])
                    }
                elif is_opp_2 and owner_party and not driver_party and (has_driver_role or narr_opp2_is_driver or not has_owner_role):
                    driver_party = {
                        "role": "driver",
                        "name_hindi": full_name,
                        "name_english": transliterate_hindi_name(full_name),
                        "address_line1": addr1,
                        "address_line2": addr2,
                        "confidence": 0.80 if opp_latin_noise else 0.95,
                        "review_flag": opp_latin_noise,
                        "had_latin_noise": opp_latin_noise,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:120])
                    }
                elif is_opp_2 and driver_party and not owner_party and (has_owner_role or narr_opp2_is_owner or has_driver_role or not has_driver_role):
                    # Opponent 2 is Vehicle Owner (even if clerical typo labeled 02 as driver while 01 is driver)
                    owner_party = {
                        "role": "vehicle_owner",
                        "name_hindi": full_name,
                        "name_english": transliterate_hindi_name(full_name),
                        "address_line1": addr1,
                        "address_line2": addr2,
                        "confidence": 0.80 if opp_latin_noise else 0.95,
                        "review_flag": opp_latin_noise,
                        "had_latin_noise": opp_latin_noise,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:120])
                    }
                elif has_driver_role and not driver_party:
                    driver_party = {
                        "role": "driver",
                        "name_hindi": full_name,
                        "name_english": transliterate_hindi_name(full_name),
                        "address_line1": addr1,
                        "address_line2": addr2,
                        "confidence": 0.80 if opp_latin_noise else 0.95,
                        "review_flag": opp_latin_noise,
                        "had_latin_noise": opp_latin_noise,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:120])
                    }
                elif has_owner_role and not owner_party:
                    owner_party = {
                        "role": "vehicle_owner",
                        "name_hindi": full_name,
                        "name_english": transliterate_hindi_name(full_name),
                        "address_line1": addr1,
                        "address_line2": addr2,
                        "confidence": 0.80 if opp_latin_noise else 0.95,
                        "review_flag": opp_latin_noise,
                        "had_latin_noise": opp_latin_noise,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:120])
                    }
                elif non_insurer_idx == 1 and not driver_party:
                    driver_party = {
                        "role": "driver",
                        "name_hindi": full_name,
                        "name_english": transliterate_hindi_name(full_name),
                        "address_line1": addr1,
                        "address_line2": addr2,
                        "confidence": 0.80 if opp_latin_noise else 0.90,
                        "review_flag": opp_latin_noise,
                        "had_latin_noise": opp_latin_noise,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:120])
                    }
                elif not owner_party:
                    owner_party = {
                        "role": "vehicle_owner",
                        "name_hindi": full_name,
                        "name_english": transliterate_hindi_name(full_name),
                        "address_line1": addr1,
                        "address_line2": addr2,
                        "confidence": 0.80 if opp_latin_noise else 0.90,
                        "review_flag": opp_latin_noise,
                        "had_latin_noise": opp_latin_noise,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:120])
                    }
            elif has_dots or has_driver_role or has_owner_role:
                # Placeholder dots or unstated name
                if has_driver_role and not driver_party:
                    driver_party = {
                        "role": "driver",
                        "name_hindi": None,
                        "name_english": None,
                        "address_line1": None,
                        "address_line2": None,
                        "confidence": 0.85,
                        "review_flag": True,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:100]),
                        "notes": "Driver name/address left blank (dots) in filed petition."
                    }
                if has_owner_role and not owner_party:
                    owner_party = {
                        "role": "vehicle_owner",
                        "name_hindi": None,
                        "name_english": None,
                        "address_line1": None,
                        "address_line2": None,
                        "confidence": 0.85,
                        "review_flag": True,
                        "source_page": title_page_num,
                        "source_evidence": clean_text_line(b[:100]),
                        "notes": "Vehicle owner name/address left blank (dots) in filed petition."
                    }

        # Check statutory Item 15 (वाहन स्वामी/मालिक का नाम व पता) if owner still missing
        def _split_item_name_and_addr(raw_str: str) -> Tuple[str, str, str]:
            parts = re.split(r"(?:,\s*)?(?:निवासी|पता|साकिन|मुकाम)\s*[:\-–]?\s*", raw_str, maxsplit=1)
            name_part, _ = sanitize_hindi_party_name(strip_party_form_labels(parts[0]).strip(" ,.-:"))
            addr_raw = clean_text_line(parts[1]) if len(parts) > 1 else ""
            addr1, addr2 = extract_multiline_address(f"निवासी {addr_raw}") if addr_raw else ("", "")
            return name_part, addr1, addr2

        if not owner_party or not owner_party.get("name_hindi"):
            m_swami = re.search(
                r"(?:वाहन\s*(?:स्वामी|मालिक)|पंजीकृत\s*(?:स्वामी|मालिक))\s*का\s*नाम(?:\s*व\s*पता)?[^\n:]*[:\-–>]\s*([^\n]+)",
                full_doc,
            )
            if m_swami:
                raw_owner_full = clean_text_line(m_swami.group(1))
                raw_owner, o_addr1, o_addr2 = _split_item_name_and_addr(raw_owner_full)
                if (
                    raw_owner
                    and len(raw_owner) > 3
                    and not is_affidavit_boilerplate(raw_owner)
                    and not re.search(r"लागू\s*नहीं|अनुसार|अज्ञात|ज्ञात\s*नहीं|\.{4,}|-{4,}", raw_owner)
                ):
                    owner_party = {
                        "role": "vehicle_owner",
                        "name_hindi": raw_owner,
                        "name_english": transliterate_hindi_name(raw_owner),
                        "address_line1": o_addr1,
                        "address_line2": o_addr2,
                        "confidence": 0.90,
                        "review_flag": False,
                        "source_page": 3,
                        "source_evidence": m_swami.group(0)
                    }

        # Check statutory Item 16 (वाहन चालक का नाम व पता) if driver still missing
        if not driver_party or not driver_party.get("name_hindi"):
            m_chalak = re.search(
                r"(?:वाहन\s*चालक|चालक|ड्रायवर|ड्राइवर)\s*का\s*नाम(?:\s*व\s*पता)?[^\n:]*[:\-–>]\s*([^\n]+)",
                full_doc,
            )
            if m_chalak:
                raw_drv_full = clean_text_line(m_chalak.group(1))
                raw_drv, d_addr1, d_addr2 = _split_item_name_and_addr(raw_drv_full)
                if (
                    raw_drv
                    and len(raw_drv) > 3
                    and not is_affidavit_boilerplate(raw_drv)
                    and not re.search(r"लागू\s*नहीं|अनुसार|अज्ञात|ज्ञात\s*नहीं|\.{4,}|-{4,}", raw_drv)
                ):
                    driver_party = {
                        "role": "driver",
                        "name_hindi": raw_drv,
                        "name_english": transliterate_hindi_name(raw_drv),
                        "address_line1": d_addr1,
                        "address_line2": d_addr2,
                        "confidence": 0.90,
                        "review_flag": False,
                        "source_page": 3,
                        "source_evidence": m_chalak.group(0)
                    }

        # If driver/owner are absent and noted as dots in text
        if not driver_party and re.search(r"वाहन\s*चालक|चालक", full_doc):
            driver_party = {
                "role": "driver",
                "name_hindi": None,
                "name_english": None,
                "address_line1": None,
                "address_line2": None,
                "confidence": 0.85,
                "review_flag": True,
                "source_page": title_page_num,
                "source_evidence": "वाहन चालक (dots in filed petition)",
                "notes": "Driver name/address left blank (dots) in filed petition."
            }
        if not owner_party and re.search(r"पंजीकृत\s*मालिक|वाहन\s*मालिक|वाहन\s*स्वामी", full_doc):
            owner_party = {
                "role": "vehicle_owner",
                "name_hindi": None,
                "name_english": None,
                "address_line1": None,
                "address_line2": None,
                "confidence": 0.85,
                "review_flag": True,
                "source_page": title_page_num,
                "source_evidence": "पंजीकृत मालिक (dots in filed petition)",
                "notes": "Vehicle owner name/address left blank (dots) in filed petition."
            }

        if driver_party:
            opponents.append(driver_party)
        if owner_party:
            opponents.append(owner_party)

        # Insurer extraction
        insurer = self._extract_insurer(target_text, pages, title_page_num)
        if insurer:
            opponents.append(insurer)

        return opponents

    def _extract_insurer(self, section_text: str, pages: List[Tuple[int, str]], title_page_num: int = 1) -> Optional[Dict[str, Any]]:
        """Identifies insurance company, extracts exact source wording, and detects branch conflicts."""
        full_doc = section_text + "\n" + "\n".join(p[1] for p in pages)

        # Policy Number if found
        m_pol = re.search(
            r"(?:पालिसी|पॉलिसी|पोलिसी|policy)\s*(?:नम्बर|नंबर|नं0|नं\.|क्र\.|क्रमांक|संख्या|no\.?)[\s\-:–]*([0-9A-Z\/\-]{5,35})",
            full_doc,
            re.IGNORECASE,
        )
        policy_num = m_pol.group(1).strip(" .,-") if m_pol else None

        # Look for exact source Hindi line mentioning insurer (must be an insurance entity, not a generic company)
        source_name_hindi = None
        source_evidences = []
        ins_line_kws = ["इंश्यो", "इन्श्यो", "इंशो", "एश्यो", "बीमा", "insurance", "assurance"]
        for p_num, p_text in pages:
            for line in p_text.split("\n"):
                l_clean = clean_text_line(line)
                if any(w in l_clean.lower() for w in ins_line_kws):
                    if not source_name_hindi and len(l_clean) < 120:
                        source_name_hindi = l_clean
                    source_evidences.append(f"Page {p_num}: {l_clean}")

        # Detect branch mentions specifically within contextual lines mentioning the insurer or policy
        branch_cities: List[str] = []
        for p_num, p_text in pages:
            p_lines = p_text.split("\n")
            for i, l in enumerate(p_lines):
                if any(k in l for k in ["कम्पनी", "कंपनी", "बीमा", "इंश्योरेंस", "इन्श्योरेंस", "insurance", "पालिसी", "पॉलिसी", "शाखा", "ब्रांच", "कार्यालय"]):
                    window = " ".join(p_lines[i:min(len(p_lines), i + 3)])
                    for pat_b, city_en in [
                        (r"(?<![\u0900-\u097F])(?:इन्दौर|इंदौर|इन्दौं)(?![\u0900-\u097F])", "Indore"),
                        (r"(?<![\u0900-\u097F])(?:भोपाल|एम\s*पी\s*नगर)(?![\u0900-\u097F])", "Bhopal"),
                        (r"(?<![\u0900-\u097F])ग्वालियर(?![\u0900-\u097F])", "Gwalior"),
                        (r"(?<![\u0900-\u097F])जबलपुर(?![\u0900-\u097F])", "Jabalpur"),
                        (r"(?<![\u0900-\u097F])उज्जैन(?![\u0900-\u097F])", "Ujjain"),
                        (r"(?<![\u0900-\u097F])रतलाम(?![\u0900-\u097F])", "Ratlam"),
                        (r"(?<![\u0900-\u097F])धार(?![\u0900-\u097F])", "Dhar"),
                    ]:
                        if re.search(pat_b, window) and city_en not in branch_cities:
                            branch_cities.append(city_en)

        primary_branch = branch_cities[0] if branch_cities else None

        for ins_entry in INSURER_LOOKUP:
            for kw in ins_entry["keywords"]:
                pat = rf"\b{re.escape(kw)}\b" if kw.isascii() else re.escape(kw)
                if re.search(pat, full_doc, re.IGNORECASE):
                    # Branch conflict detection: multiple distinct branch cities
                    branch_ambiguous = len(branch_cities) > 1
                    if branch_ambiguous:
                        branch_val = " / ".join(sorted(branch_cities))
                        cc_line_val = f"CC: 1. {ins_entry['canonical_name']}, [Branch ambiguous: {branch_val}]."
                        review_needed = True
                        note = f"Multiple distinct office addresses specified in petition: {branch_val}. Branch not assumed; flagged for review."
                    elif len(branch_cities) == 1:
                        single_city = list(branch_cities)[0]
                        branch_val = f"{single_city} branch"
                        cc_line_val = f"CC: 1. {ins_entry['canonical_name']}, {single_city} branch."
                        review_needed = False
                        note = None
                    else:
                        branch_val = None
                        cc_line_val = f"CC: 1. {ins_entry['canonical_name'].rstrip('.')}."
                        review_needed = False
                        note = None

                    insurer_res = {
                        "role": "insurance_company",
                        "short_slug": ins_entry["short_name"],
                        "name_hindi": source_name_hindi or None,
                        "name_english": ins_entry["canonical_name"],
                        "name_kruti_dev": ins_entry["kruti_dev_name"],
                        "branch": branch_val,
                        "primary_branch": primary_branch,
                        "cc_line": cc_line_val,
                        "confidence": 0.90 if branch_ambiguous else 0.95,
                        "review_flag": review_needed,
                        "source_page": title_page_num,
                        "source_evidence": "; ".join(source_evidences[:3]) if source_evidences else f"Matched insurer keyword '{kw}' in petition text."
                    }
                    if note:
                        insurer_res["notes"] = note
                    if policy_num:
                        insurer_res["policy_number"] = policy_num
                    return insurer_res

        # Fallback for unlisted general insurers
        if source_name_hindi:
            kruti_name = unicode_to_kruti_dev(source_name_hindi)
            en_name = transliterate_hindi_name(source_name_hindi)
            branch_ambiguous = len(branch_cities) > 1
            if branch_ambiguous:
                branch_val = " / ".join(sorted(branch_cities))
                cc_line_val = f"CC: 1. {en_name}, [Branch ambiguous: {branch_val}]."
            elif len(branch_cities) == 1:
                single_city = list(branch_cities)[0]
                branch_val = f"{single_city} branch"
                cc_line_val = f"CC: 1. {en_name}, {single_city} branch."
            else:
                branch_val = None
                cc_line_val = f"CC: 1. {en_name}." if en_name else ""

            return {
                "role": "insurance_company",
                "short_slug": "generic_insurer",
                "name_hindi": source_name_hindi,
                "name_english": en_name,
                "name_kruti_dev": kruti_name,
                "branch": branch_val,
                "cc_line": cc_line_val,
                "confidence": 0.85,
                "review_flag": True,
                "source_page": title_page_num,
                "source_evidence": source_name_hindi,
                "notes": "Unlisted insurance company identified from petition text."
            }

        return None

    # -------------------------------------------------------------------------
    # 5. Report Building
    # -------------------------------------------------------------------------
    def _build_report(
        self,
        source_file: str,
        case: Dict,
        vehicle: Dict,
        accident: Dict,
        parties: List[Dict],
        cover_letter: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        confidences = []
        if case.get("confidence"): confidences.append(case["confidence"])
        if vehicle.get("confidence"): confidences.append(vehicle["confidence"])
        if accident.get("confidence"): confidences.append(accident["confidence"])
        for p in parties:
            if p.get("confidence"): confidences.append(p["confidence"])

        overall_conf = min(confidences) if confidences else 0.0

        missing_fields = []
        if not case.get("case_number"): missing_fields.append("case.case_number (blank on filing)")
        if not vehicle.get("registration_number"): missing_fields.append("vehicle.registration_number")
        if not accident.get("date"): missing_fields.append("accident.date")

        claimant_party = next((p for p in parties if p.get("role") == "claimant"), None)
        driver_party = next((p for p in parties if p.get("role") == "driver"), None)
        owner_party = next((p for p in parties if p.get("role") == "vehicle_owner"), None)

        for p in parties:
            if p["role"] in ["driver", "vehicle_owner"] and not p.get("name_hindi"):
                missing_fields.append(f"{p['role']}.name (placeholder dots in petition)")

        report: Dict[str, Any] = {
            "source_file": source_file,
            "overall_confidence": round(overall_conf, 2),
            "requires_human_review": overall_conf < 0.80 or len(missing_fields) > 0,
            "missing_fields": missing_fields,
            "parties_extracted_count": len(parties),
            "claimant_count": claimant_party.get("claimant_count", 1) if claimant_party else 0,
            "has_co_claimants": claimant_party.get("has_co_claimants", False) if claimant_party else False,
            "co_claimants_suffix": claimant_party.get("co_claimants_suffix") if claimant_party else None,
            "combined_driver_owner": bool(
                (driver_party and driver_party.get("is_combined_driver_owner"))
                or (owner_party and owner_party.get("is_combined_driver_owner"))
            ),
            "ocr_engine": "Tesseract 5.x (hin+eng, 300 DPI)"
        }
        if cover_letter:
            report["cover_letter"] = cover_letter
        return report
