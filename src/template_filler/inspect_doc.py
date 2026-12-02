"""
Phase 2 Template Inspection Script
Reads legacy .doc files using olefile and extracts text content for analysis.
Does NOT modify original files.
"""
import os
import sys
import json
import struct
import re
from pathlib import Path

TEMPLATE_DIR = Path(r"c:\Users\Dell\Documents\GitHub\PETITION-automation\templates")
OUTPUT_DIR   = Path(r"c:\Users\Dell\Documents\GitHub\PETITION-automation\output\test_phase2")

def is_ole_file(path):
    """Check OLE2 magic bytes: D0 CF 11 E0 A1 B1 1A E1"""
    try:
        with open(path, 'rb') as f:
            magic = f.read(8)
        return magic == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
    except Exception as e:
        return False

def extract_text_from_doc(path):
    """
    Extract raw text from a .doc OLE2 file using olefile.
    Reads the WordDocument stream and extracts the text content via the
    table stream (character positions). Falls back to crude byte scanning
    if structured extraction fails.
    """
    try:
        import olefile
        ole = olefile.OleFileIO(str(path))
        
        streams = ole.listdir()
        stream_names = ['/'.join(s) for s in streams]
        
        results = {
            "file": path.name,
            "ole_streams": stream_names,
            "text_content": "",
            "encoding_hints": [],
            "method": ""
        }
        
        # Try to read WordDocument stream for text extraction
        if ole.exists('WordDocument'):
            wd_data = ole.openstream('WordDocument').read()
            results["worddocument_size"] = len(wd_data)
            
            # FIB (File Information Block) starts at byte 0
            # Magic number at offset 0: 0xA5EC (Word document)
            magic = struct.unpack_from('<H', wd_data, 0)[0]
            results["fib_magic"] = hex(magic)
            
            # Extract raw text via table stream
            text_extracted = extract_text_via_streams(ole, wd_data)
            results["text_content"] = text_extracted
            results["method"] = "ole_stream_extraction"
            
            # Check for Unicode (Hindi Devanagari range U+0900-U+097F)
            for chunk in [text_extracted]:
                if any('\u0900' <= c <= '\u097F' for c in chunk):
                    results["encoding_hints"].append("unicode_devanagari_detected")
                if any(0x20 <= ord(c) <= 0x7E for c in chunk):
                    results["encoding_hints"].append("ascii_range_present")
        
        ole.close()
        return results
        
    except ImportError:
        return {"error": "olefile not installed", "file": path.name}
    except Exception as e:
        return {"error": str(e), "file": path.name}


def extract_text_via_streams(ole, wd_data):
    """Extract text from Word binary format using table stream."""
    try:
        # Read FIB fields to find text boundaries
        # nFib at offset 2
        nFib = struct.unpack_from('<H', wd_data, 2)[0]
        
        # fComplex at offset 0x0A bit 2 — if set, text is stored differently
        flags = struct.unpack_from('<H', wd_data, 0x0A)[0]
        fComplex = bool(flags & 0x0004)
        fEncrypted = bool(flags & 0x0100)
        
        # fcMin at offset 0x18 (4 bytes) — start of text in data stream
        # ccpText at offset 0x4C (4 bytes) — number of chars
        fcMin = struct.unpack_from('<I', wd_data, 0x18)[0]
        
        # Get ccpText (character count)
        if len(wd_data) > 0x60:
            ccpText = struct.unpack_from('<I', wd_data, 0x4C)[0]
        else:
            ccpText = 0
        
        info_lines = [
            f"nFib={nFib} (Word version indicator)",
            f"fComplex={fComplex} (complex format={fComplex})",
            f"fEncrypted={fEncrypted}",
            f"fcMin={fcMin}",
            f"ccpText={ccpText} chars",
        ]
        
        # Try table stream (1Table or 0Table)
        table_name = '1Table' if (flags & 0x0200) else '0Table'
        
        # Read raw text — for Word 97-2003 binary format:
        # Text is in the WordDocument stream starting at fcMin
        # with possible Unicode (UCS-2 LE) encoding
        
        text_parts = []
        text_parts.append("=== FIB Info ===")
        text_parts.extend(info_lines)
        text_parts.append(f"Table stream: {table_name}")
        text_parts.append("")
        
        # Brute-force text extraction: scan for printable ASCII and Unicode sequences
        raw = wd_data
        
        # Try Unicode (UCS-2 LE) extraction — look for Devanagari characters
        unicode_chars = []
        i = 0
        while i + 1 < len(raw):
            cp = struct.unpack_from('<H', raw, i)[0]
            if 0x0900 <= cp <= 0x097F:  # Devanagari range
                unicode_chars.append(chr(cp))
            elif cp == 0x000D:  # CR
                if unicode_chars:
                    unicode_chars.append('\n')
            i += 2
        
        if unicode_chars:
            text_parts.append("=== Unicode Devanagari Text Found ===")
            text_parts.append(''.join(unicode_chars))
        
        # Also extract ASCII/Latin runs
        ascii_run = []
        ascii_runs = []
        for byte in raw:
            if 0x20 <= byte <= 0x7E:
                ascii_run.append(chr(byte))
            else:
                if len(ascii_run) >= 4:
                    ascii_runs.append(''.join(ascii_run))
                ascii_run = []
        if ascii_run:
            ascii_runs.append(''.join(ascii_run))
        
        # Filter for meaningful ASCII runs (not binary noise)
        meaningful = [r for r in ascii_runs if len(r) >= 6 and not r.startswith('MFC') 
                     and re.search(r'[a-zA-Z]{3,}', r)]
        
        text_parts.append("=== ASCII/Latin Text Runs ===")
        text_parts.extend(meaningful[:100])  # First 100 meaningful runs
        
        return '\n'.join(text_parts)
        
    except Exception as e:
        return f"Extraction error: {e}"


def scan_for_highlight_markers(raw_bytes):
    """Look for highlight-related bytes in Word binary format."""
    # In Word binary, character properties include highlight color.
    # Color codes: 0=auto, 7=yellow. We scan for sprmCHighlight (0x2A0F).
    results = []
    marker = b'\x0f\x2a'  # sprmCHighlight in little-endian
    idx = 0
    while True:
        pos = raw_bytes.find(marker, idx)
        if pos == -1:
            break
        if pos + 2 < len(raw_bytes):
            color = raw_bytes[pos + 2]
            results.append(f"  Highlight marker at offset {pos}: color={color} ({'yellow' if color == 7 else 'other'})")
        idx = pos + 1
    return results


def main():
    templates = list(TEMPLATE_DIR.glob("*.doc"))
    
    if not templates:
        print("ERROR: No .doc files found in templates/")
        sys.exit(1)
    
    print(f"Found {len(templates)} template files:")
    for t in templates:
        print(f"  {t.name}  ({t.stat().st_size} bytes)")
    print()
    
    all_results = {}
    
    for template_path in sorted(templates):
        print(f"\n{'='*60}")
        print(f"Inspecting: {template_path.name}")
        print(f"{'='*60}")
        
        # Verify OLE2 format
        is_ole = is_ole_file(template_path)
        print(f"  OLE2 format: {is_ole}")
        
        if not is_ole:
            print(f"  SKIP: Not a valid OLE2/Word binary file")
            all_results[template_path.name] = {"error": "Not OLE2 format"}
            continue
        
        result = extract_text_from_doc(template_path)
        all_results[template_path.name] = result
        
        # Print summary
        print(f"  Method: {result.get('method', 'N/A')}")
        print(f"  OLE streams: {result.get('ole_streams', [])}")
        print(f"  WordDocument size: {result.get('worddocument_size', 'N/A')} bytes")
        print(f"  FIB magic: {result.get('fib_magic', 'N/A')}")
        print(f"  Encoding hints: {result.get('encoding_hints', [])}")
        
        # Check for highlight markers in raw file
        try:
            import olefile
            ole = olefile.OleFileIO(str(template_path))
            if ole.exists('WordDocument'):
                raw = ole.openstream('WordDocument').read()
                highlights = scan_for_highlight_markers(raw)
                print(f"  Yellow highlight markers: {len(highlights)}")
                for h in highlights[:5]:
                    print(h)
            ole.close()
        except Exception as e:
            print(f"  Highlight scan error: {e}")
        
        # Show first 3000 chars of text
        text = result.get('text_content', '')
        if text:
            print(f"\n  === Extracted Content (first 3000 chars) ===")
            print(text[:3000])
    
    # Save full results
    out_path = OUTPUT_DIR / "inspection_results.json"
    # Convert non-serializable items
    serializable = {}
    for k, v in all_results.items():
        sv = {}
        for fk, fv in v.items():
            sv[fk] = str(fv)[:2000] if isinstance(fv, str) else fv
        serializable[k] = sv
    
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(serializable, f, indent=2, ensure_ascii=False)
    print(f"\n\nFull results saved to: {out_path}")

if __name__ == '__main__':
    main()
