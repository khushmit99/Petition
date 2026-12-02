"""
Phase 3 - Initial Inspection of Sample Petition PDFs
Extracts embedded text, detects scanned images, evaluates OCR need.
Saves full UTF-8 dump and metadata to output/test_phase3/.
"""

import json
from pathlib import Path
import fitz  # PyMuPDF

REPO_ROOT = Path(r"c:\Users\Dell\Documents\GitHub\PETITION-automation")
SAMPLES_DIR = REPO_ROOT / "samples"
OUT_DIR = REPO_ROOT / "output" / "test_phase3"
OUT_DIR.mkdir(parents=True, exist_ok=True)

samples = [
    SAMPLES_DIR / "petition_copy_19.pdf",
    SAMPLES_DIR / "petition_copy_5_1.pdf",
]

report = {}

for sample_path in samples:
    if not sample_path.exists():
        report[sample_path.name] = {"error": "File not found"}
        continue

    doc = fitz.open(str(sample_path))
    sample_data = {
        "filename": sample_path.name,
        "page_count": len(doc),
        "pages": []
    }

    full_text_pages = []

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        text = page.get_text()
        images = page.get_images()

        img_list = []
        for img in images:
            xref = img[0]
            try:
                base_img = doc.extract_image(xref)
                img_list.append({
                    "xref": xref,
                    "ext": base_img.get("ext"),
                    "width": base_img.get("width"),
                    "height": base_img.get("height"),
                    "bpc": base_img.get("bpc")
                })
            except Exception as e:
                img_list.append({"xref": xref, "error": str(e)})

        page_info = {
            "page_num": page_idx + 1,
            "text_length": len(text.strip()),
            "has_selectable_text": len(text.strip()) > 50,
            "image_count": len(images),
            "images": img_list,
            "raw_text": text
        }
        sample_data["pages"].append(page_info)
        full_text_pages.append(f"--- PAGE {page_idx + 1} ---\n{text}\n")

    # Save full text dump
    dump_path = OUT_DIR / f"{sample_path.stem}_text_dump.txt"
    with open(dump_path, "w", encoding="utf-8") as f:
        f.writelines(full_text_pages)

    report[sample_path.name] = {
        "page_count": sample_data["page_count"],
        "pages_summary": [
            {
                "page": p["page_num"],
                "text_length": p["text_length"],
                "has_selectable_text": p["has_selectable_text"],
                "image_count": p["image_count"]
            }
            for p in sample_data["pages"]
        ]
    }

out_report_path = OUT_DIR / "samples_inspection_summary.json"
with open(out_report_path, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

print(f"Inspection complete. Results written to {OUT_DIR}")
