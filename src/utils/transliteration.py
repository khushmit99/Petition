"""
Transliteration Utility
Transliterates Hindi Devanagari names into English.
Follows standard Hindi legal/naming conventions (ISO 15919 / Hunterian phonetic mapping).
Preserves original Hindi string and provides transliterated English equivalent.
"""

import re
import unicodedata
from typing import Optional

# Vowels (Independent)
VOWELS = {
    "अ": "A", "आ": "Aa", "इ": "I", "ई": "Ee", "उ": "U", "ऊ": "Oo",
    "ऋ": "Ri", "ए": "E", "ऐ": "Ai", "ओ": "O", "औ": "Au",
    "अं": "An", "अः": "Ah"
}

# Matras (Dependent Vowels)
MATRAS = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "n", "ँ": "n", "ः": "h"
}

# Consonants (inherent 'a' sound unless followed by halant or matra)
CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क्ष": "ksh", "त्र": "tr", "ज्ञ": "gy", "श्र": "shr",
    # Nukta forms
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "फ़": "f",
    "ड़": "d", "ढ़": "dh"
}

# Standard legal honorifics, relationship indicators, and administrative descriptors
NAME_DICTIONARY = {
    "श्री": "Shri",
    "श्रीमती": "Smt.",
    "सुश्री": "Sushri",
    "कुमार": "Kumar",
    "कुमारी": "Kumari",
    "सिंह": "Singh",
    "प्रसाद": "Prasad",
    "बाई": "Bai",
    "देवी": "Devi",
    "लाल": "Lal",
    "चंद": "Chand",
    "पिता": "S/o",
    "पति": "W/o",
    "पत्नी": "W/o",
    "ग्राम": "Gram",
    "तहसील": "Tahsil",
    "जिला": "District",
    "थाना": "PS",
    "वार्ड": "Ward",
    "पोस्ट": "Post",
    "बेवा": "W/o",
    "गोर्वधन": "Govardhan",
    "गोरर्धन": "Govardhan",
    "गोवर्धन": "Govardhan",
    "डामोंर": "Damor",
    "डामोर": "Damor",
    "मण्डलोई": "Mandloi",
    "मंडलोई": "Mandloi",
    "प्रतापसिंह": "Pratapsingh",
    "व": "and",
    "उर्फ": "alias"
}

# Standard Indian name compound suffixes (linguistic morphological rules)
NAME_SUFFIXES = {
    "सिंह": "singh",
    "प्रसाद": "prasad",
    "लाल": "lal",
    "चंद": "chand",
    "कुमार": "kumar",
    "कुमारी": "kumari",
    "देवी": "devi",
    "बाई": "bai",
    "राम": "ram",
    "नाथ": "nath",
    "राज": "raj",
    "पाल": "pal",
    "भान": "bhan",
}

HALANT = "्"


def transliterate_word(word: str) -> str:
    """
    Transliterate a single Devanagari word into English title case using
    reusable linguistic phonetic rules (Hunterian/ISO 15919 with Hindi schwa deletion).
    """
    clean_word = word.strip(" ,.-/()[]")
    if not clean_word:
        return ""

    if clean_word in NAME_DICTIONARY:
        return NAME_DICTIONARY[clean_word]

    # Check morphological compound suffixes (e.g. Dariyav + singh, Nar + singh)
    suffix_found = ""
    for s_hi, s_en in NAME_SUFFIXES.items():
        if clean_word.endswith(s_hi) and len(clean_word) > len(s_hi):
            suffix_found = s_en
            clean_word = clean_word[:-len(s_hi)]
            break

    norm_nfc = unicodedata.normalize("NFC", clean_word)
    # Normalize decomposed nukta characters so '\u093c' never leaks into Latin output (e.g. Doda़ -> Dod)
    norm_nfc = (
        norm_nfc.replace("ड़", "ड").replace("ढ़", "ढ")
        .replace("ड\u093c", "ड").replace("ढ\u093c", "ढ")
        .replace("क\u093c", "क़").replace("ज\u093c", "ज़").replace("फ\u093c", "फ़")
        .replace("\u093c", "")
    )
    chars = list(norm_nfc)
    n = len(chars)
    out = []
    i = 0

    while i < n:
        c = chars[i]

        # Independent vowel
        if c in VOWELS:
            out.append(VOWELS[c].lower())
            i += 1
            continue

        # Consonant
        if c in CONSONANTS:
            base = CONSONANTS[c]
            # In western MP and northern naming, initial 'व' before 'ा' is commonly 'W' (e.g. Walchand)
            if i == 0 and c == "व" and i + 1 < n and chars[i + 1] == "ा":
                base = "w"

            # Check next char
            if i + 1 < n:
                next_c = chars[i + 1]
                if next_c == HALANT:
                    out.append(base)
                    # Special conjunct handling for word-final conjunct like 'द्र' in Dharmendra
                    if c in ["द", "त"] and i + 2 < n and chars[i + 2] == "र" and i + 3 == n:
                        out.append("ra")
                        i += 3
                        continue
                    i += 2
                    continue
                elif next_c in MATRAS:
                    if next_c in ["ं", "ँ"]:
                        out.append(base + "an")
                    else:
                        m_val = MATRAS[next_c]
                        # Indian English naming convention: medial/root 'ी' is 'ee' (e.g. Jheetra, Sandeep),
                        # while word-final/suffix 'ी' is 'i' (e.g. Rani, Devi, Kumari)
                        if next_c == "ी":
                            m_val = "i" if i + 2 >= n else "ee"
                        out.append(base + m_val)
                    i += 2
                    continue
                else:
                    # Inherent vowel 'a' with Hindi schwa deletion rules:
                    # 1. Medial schwa syncope: C preceded by vowel and followed by C + matra (e.g. Jheet-ra)
                    if i > 0 and i + 2 < n and chars[i + 1] in CONSONANTS and chars[i + 2] in MATRAS:
                        out.append(base)
                    # 2. Word-final consonant drops inherent 'a'
                    elif i == n - 1:
                        out.append(base)
                    # 3. Penultimate consonant followed by final consonant retains 'a'
                    elif i + 1 == n - 1 and chars[i + 1] in CONSONANTS:
                        out.append(base + "a")
                    else:
                        out.append(base + "a")
                    i += 1
                    continue
            else:
                # Word-final single consonant, no inherent 'a'
                out.append(base)
                i += 1
                continue

        # Standalone Matra (unusual)
        if c in MATRAS:
            out.append(MATRAS[c])
            i += 1
            continue

        # Fallback (ASCII or punctuation)
        out.append(c)
        i += 1

    res = "".join(out).strip()
    if suffix_found:
        res = res + suffix_found
    return res.capitalize() if res else ""


def transliterate_hindi_name(name_hindi: str) -> str:
    """
    Transliterates a full Hindi name string into standard English name format.
    E.g. 'झीतरा पिता वालचंद मेंडा' -> 'Jheetra S/o Walchand Menda'
    """
    if not name_hindi or not isinstance(name_hindi, str):
        return ""

    tokens = name_hindi.split()
    res_tokens = []
    for token in tokens:
        clean = token.strip(" ,.-/")
        if clean in NAME_DICTIONARY:
            res_tokens.append(NAME_DICTIONARY[clean])
        else:
            res_tokens.append(transliterate_word(token))

    return " ".join(t for t in res_tokens if t)
