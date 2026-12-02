"""
Phase 2 - Deep run-level inspection of master_template_inspect.docx
Reads the Word COM-converted working copy using python-docx.
Does NOT modify any file in templates/.
"""
import json
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn

DOCX = Path(r"c:\Users\Dell\Documents\GitHub\PETITION-automation\output\test_phase2\master_template_inspect.docx")
OUT  = Path(r"c:\Users\Dell\Documents\GitHub\PETITION-automation\output\test_phase2\docx_inspection.json")

doc = Document(str(DOCX))
results = {"page_setup": {}, "header_footer": {}, "paragraphs": [], "tables": []}

sec = doc.sections[0]
results["page_setup"] = {
    "page_width_mm":      round(sec.page_width.mm, 1),
    "page_height_mm":     round(sec.page_height.mm, 1),
    "left_margin_mm":     round(sec.left_margin.mm, 1),
    "right_margin_mm":    round(sec.right_margin.mm, 1),
    "top_margin_mm":      round(sec.top_margin.mm, 1),
    "bottom_margin_mm":   round(sec.bottom_margin.mm, 1),
    "orientation":        str(sec.orientation),
}

hdr_paras = []
if sec.header:
    for p in sec.header.paragraphs:
        hdr_paras.append({"text": p.text, "alignment": str(p.alignment)})
results["header_footer"]["header"] = hdr_paras

ftr_paras = []
if sec.footer:
    for p in sec.footer.paragraphs:
        ftr_paras.append({"text": p.text, "alignment": str(p.alignment)})
results["header_footer"]["footer"] = ftr_paras

for i, para in enumerate(doc.paragraphs):
    pf = para.paragraph_format
    p_info = {
        "index": i,
        "style": para.style.name if para.style else None,
        "alignment": str(para.alignment),
        "text": para.text[:300],
        "space_before_pt": pf.space_before.pt if pf.space_before else None,
        "space_after_pt":  pf.space_after.pt  if pf.space_after  else None,
        "runs": []
    }
    for j, run in enumerate(para.runs):
        rPr = run._r.find(qn("w:rPr"))
        highlight_color = None
        if rPr is not None:
            hl = rPr.find(qn("w:highlight"))
            if hl is not None:
                highlight_color = hl.get(qn("w:val"))
        fn = run.font.name
        is_kruti = bool(fn and "kruti" in fn.lower())
        r_info = {
            "index": j,
            "text": run.text[:200],
            "font_name": fn,
            "font_size_pt": run.font.size.pt if run.font.size else None,
            "bold": run.bold,
            "italic": run.italic,
            "highlight": highlight_color,
            "is_kruti_dev": is_kruti,
        }
        p_info["runs"].append(r_info)
    results["paragraphs"].append(p_info)

for ti, table in enumerate(doc.tables):
    t_info = {"table_index": ti, "rows": len(table.rows), "cols": len(table.columns), "cells": []}
    for ri, row in enumerate(table.rows):
        for ci, cell in enumerate(row.cells):
            t_info["cells"].append({"row": ri, "col": ci, "text": cell.text[:300]})
    results["tables"].append(t_info)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

import sys
sys.stderr.write("Done. Paragraphs={} Tables={}\n".format(len(results["paragraphs"]), len(results["tables"])))
