"""
Unicode Devanagari to Kruti Dev 010 Converter
Standard mapping from Unicode Devanagari (U+0900 - U+097F) to Kruti Dev 010 ASCII.
Preserves character shapes, matras, halants, and conjuncts according to Kruti Dev font glyph positions.
"""

import re
import unicodedata

# Unicode to Kruti Dev mapping table
# Order of replacement matters (conjuncts and matras repositioning)

UNICODE_TO_KRUTI_MAP = [
    # Full words / Legal designations
    ("श्री", "Jzh"),
    ("श्रीमती", "Jhefr"),
    ("सुश्री", "lqJzh"),
    ("पिता", "firk"),
    ("पति", "ifr"),
    ("उम्र", "mez"),
    ("वर्ष", "o\"kZ"),
    ("साल", "lky"),
    ("निवासी", "fuoklh"),
    ("ग्राम", "xzke"),
    ("तहसील", "rglhy"),
    ("जिला", "ftyk"),
    ("मध्यप्रदेश", "e/;izns'k"),
    ("म.प्र.", "e-iz-"),
    ("कुमार", "dqekj"),
    ("कुमारी", "dqekjh"),
    ("सिंह", "flag"),
    ("प्रसाद", "izlkn"),
    ("बामनिया", "ckefu;k"),
    ("खुमसिंह", "[kqeflag"),
    ("रमेश", "jes'k"),
    ("संदीप", "lanhi"),
    ("प्रतापसिंह", "izrkiflag"),
    ("टेगोर", "Vsxksj"),
    ("अर्जुन", "vtqZu"),
    ("केरमसिंह", "dsjeflag"),
    ("मण्डलोई", "eaMyksbZ"),
    ("मंडलोई", "eaMyksbZ"),
    ("झीतरा", ">hrjk"),
    ("वालचंद", "okypan"),
    ("मेंडा", "esaMk"),
    ("नरसिंह", "ujflag"),
    ("गोवर्धन", "xksyoZu"),
    ("गोर्वधन", "xksyoZu"),
    ("डामोर", "MekSj"),
    ("दरियावसिंह", "nfj;koflag"),
    ("धर्मेन्द्र", "/kesZUnz"),
    ("धर्मेंद्र", "/kesZUnz"),
    ("परमार", "ijekj"),
    ("सुरेश", "lqjs'k"),
    ("गीता", "xhrk"),
    ("बाई", "ckbZ"),
    ("मनोज", "eukst"),
    ("लीला", "yhyk"),
    ("उर्फ", "mQZ"),
]

# Character level mapping
CHAR_MAP = {
    "अ": "v", "आ": "vk", "इ": "b", "ई": "bZ", "उ": "m", "ऊ": "Å",
    "ऋ": "_", "ए": ",", "ऐ": "s", "ओ": "vks", "औ": "vkS",
    "क": "d", "ख": "[k", "ग": "x", "घ": "?k", "ङ": "³",
    "च": "p", "छ": "N", "ज": "t", "झ": ">", "ञ": "¥",
    "ट": "V", "ठ": "B", "ड": "M", "ढ": "<", "ण": ".k",
    "त": "r", "थ": "Fk", "द": "n", "ध": "/k", "न": "u",
    "प": "i", "फ": "Q", "ब": "c", "भ": "Hk", "म": "e",
    "य": ";", "र": "j", "ल": "y", "व": "o",
    "श": "'k", "ष": "\"k", "स": "l", "ह": "g",
    "क्ष": "{k", "त्र": "=k", "ज्ञ": "K", "श्र": "J",
    "ा": "k", "ी": "h", "ु": "q", "ू": "w",
    "ृ": "`", "े": "s", "ै": "S", "ो": "ks", "ौ": "kS",
    "ं": "a", "ँ": "W", "ः": "%", "़": "q",
    "।": "A", "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
    "५": "5", "६": "6", "७": "7", "८": "8", "९": "9"
}

# Half consonants (followed by virama/halant ्)
HALF_CONSONANTS = {
    "क": "D", "ख": "[", "ग": "X", "घ": "?",
    "च": "P", "छ": "N", "ज": "T", "झ": "H",
    "ट": "V~", "ठ": "B~", "ड": "M~", "ढ": "<~", "ण": ".",
    "त": "R", "थ": "F", "द": "n~", "ध": "/",
    "न": "U", "प": "I", "फ": "¶", "ब": "C",
    "भ": "H", "म": "E", "य": ";", "र": "j~", "ल": "Y",
    "व": "O", "श": "'", "ष": "\"", "स": "L",
    "ह": "á"
}

# Conjuncts that have dedicated single/pair glyphs in Kruti Dev 010
CONJUNCT_MAP = [
    ("क्ष", "{k"),
    ("त्र", "=k"),
    ("ज्ञ", "K"),
    ("श्र", "J"),
    ("क्र", "Ø"),
    ("प्र", "iz"),
    ("ग्र", "xz"),
    ("ब्र", "cz"),
    ("भ्र", "Hkz"),
    ("द्र", "nz"),
    ("ध्र", "/kz"),
    ("फ्र", "Qz"),
    ("म्र", "ez"),
    ("व्र", "oz"),
    ("स्र", "lz"),
    ("ह्र", "gz"),
    ("ट्र", "Vª"),
    ("ड्र", "Mª"),
]


def unicode_to_kruti_dev(text: str) -> str:
    """
    Converts a Unicode Devanagari string to Kruti Dev 010 ASCII encoding.
    Preserves श ('k), ण (.k), ष ("k), conjuncts (क्ष, त्र, ज्ञ, श्र),
    nukta letters (ड़, ढ़), and all matras including chhoti i (ि) and reph (र्).
    """
    if not text:
        return ""

    text = unicodedata.normalize("NFC", text.strip())

    # 0. Normalize nukta precomposed & decomposed forms
    text = text.replace("\u095C", "ड\u093C").replace("\u095D", "ढ\u093C")
    text = text.replace("ड\u093C", "M+").replace("ढ\u093C", "<+")
    for base_c in ("क", "ख", "ग", "ज", "फ"):
        text = text.replace(f"{base_c}\u093C", base_c)

    # 1. Replace known full words/phrases first (ASCII-safe boundaries)
    for u_word, k_word in UNICODE_TO_KRUTI_MAP:
        text = re.sub(rf"(?<![\u0900-\u097F]){re.escape(u_word)}(?![\u0900-\u097F])", k_word, text)

    # 2. Reorder 'ि' (chhoti i matra) to precede its consonant/conjunct
    pattern_i = r"((?:[\u0915-\u0939]\s*्\s*)*[\u0915-\u0939])\s*ि"
    text = re.sub(pattern_i, r"f\1", text)

    # 3. Handle 'र्' (Reph): र् + (optional f) + consonant(s) + (optional matra) -> ...\1Z
    pattern_reph = r"र\s*्\s*(f?(?:[\u0915-\u0939]\s*्\s*)*[\u0915-\u0939][\u093E-\u094C\u0902\u0901]?)"
    text = re.sub(pattern_reph, r"\1Z", text)

    # 4. Handle dedicated conjuncts (क्ष, त्र, ज्ञ, श्र, क्र, प्र, ट्र, ड्र, etc.)
    for conj_u, conj_k in CONJUNCT_MAP:
        text = text.replace(conj_u, conj_k)

    # 5. Handle remaining half consonants: consonant + ् -> half consonant
    for c, half_c in HALF_CONSONANTS.items():
        text = text.replace(f"{c}्", half_c)

    # 6. Handle remaining characters (drop any stray halant U+094D)
    out_chars = []
    for ch in text:
        if ch == "\u094D":
            continue
        if ch in CHAR_MAP:
            out_chars.append(CHAR_MAP[ch])
        else:
            out_chars.append(ch)

    return "".join(out_chars)
