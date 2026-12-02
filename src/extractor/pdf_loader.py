"""
PDF Loader Module
Inspects input PDF files, extracts embedded text layers, and renders high-res
page images (300 DPI) for OCR pre-processing.
"""

import io
from pathlib import Path
from typing import Dict, List, Tuple
import fitz  # PyMuPDF
from PIL import Image


class PDFLoader:
    def __init__(self, dpi: int = 300):
        self.dpi = dpi
        self.zoom = dpi / 72.0
        self.matrix = fitz.Matrix(self.zoom, self.zoom)

    def load_pdf(self, pdf_path: Path) -> Dict:
        """
        Loads a PDF and returns page count, embedded text per page, and page images.
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        doc = fitz.open(str(pdf_path))
        pages_data = []

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            raw_text = page.get_text()
            
            # Check if text looks like valid text or garbage OCR artifact
            # A valid Hindi/English text layer has significant legible word sequences
            has_embedded_text = len(raw_text.strip()) > 50

            # Render page image at high DPI
            pix = page.get_pixmap(matrix=self.matrix)
            img = Image.open(io.BytesIO(pix.tobytes("png")))

            pages_data.append({
                "page_num": page_idx + 1,
                "has_embedded_text": has_embedded_text,
                "embedded_text": raw_text,
                "image": img,
                "width": pix.width,
                "height": pix.height
            })

        return {
            "file_name": pdf_path.name,
            "file_path": str(pdf_path),
            "page_count": len(doc),
            "pages": pages_data
        }
