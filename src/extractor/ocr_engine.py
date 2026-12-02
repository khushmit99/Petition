"""
OCR Engine Module
Pre-processes page images and executes Tesseract OCR for Devanagari Hindi and English.
"""

from pathlib import Path
from typing import Dict, Optional
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import pytesseract

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if Path(TESSERACT_PATH).exists():
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


class OCREngine:
    def __init__(self, languages: str = "hin+eng"):
        self.languages = languages

    def preprocess_image(self, img: Image.Image) -> Image.Image:
        """
        Enhance scan for Devanagari Hindi and English OCR.
        Converting to grayscale preserves clean character shapes and diacritics
        without introducing high-contrast sharpening artifacts.
        """
        return img.convert("L")

    def extract_text(self, img: Image.Image, psm: Optional[int] = None) -> str:
        """
        Runs Tesseract OCR on a PIL Image.
        Default: automatic page segmentation (supports multi-column legal petitions and headers).
        """
        processed_img = self.preprocess_image(img)
        config = f"--oem 3 --psm {psm}" if psm is not None else "--oem 3"
        try:
            text = pytesseract.image_to_string(processed_img, lang=self.languages, config=config)
            if psm is None and len(text.strip()) < 150:
                # Safe fallback for sparse/low-contrast scans without degrading clean pages
                enhanced = ImageOps.autocontrast(processed_img, cutoff=2)
                for fallback_psm in (6, 4):
                    alt_text = pytesseract.image_to_string(
                        enhanced, lang=self.languages, config=f"--oem 3 --psm {fallback_psm}"
                    )
                    if len(alt_text.strip()) > len(text.strip()):
                        text = alt_text
            return text
        except Exception:
            return pytesseract.image_to_string(processed_img, lang=self.languages)

    def extract_text_hin(self, img: Image.Image, psm: int = 6) -> str:
        """Runs pure Devanagari ('hin') OCR with contrast normalization to eliminate Latin noise."""
        processed_img = ImageOps.autocontrast(self.preprocess_image(img), cutoff=2)
        try:
            return pytesseract.image_to_string(processed_img, lang="hin", config=f"--oem 3 --psm {psm}")
        except Exception:
            return pytesseract.image_to_string(processed_img, lang="hin")
