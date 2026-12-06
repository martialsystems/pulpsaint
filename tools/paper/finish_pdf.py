"""Sets the PDF metadata (author, title, subject) with pypdf and keeps the tag structure.
usage: python3 tools/paper/finish_pdf.py in.pdf out.pdf"""
import sys

from pypdf import PdfReader, PdfWriter

src, dst = sys.argv[1:3]
r = PdfReader(src)
w = PdfWriter(clone_from=r)
w.add_metadata({
    "/Title": r.metadata.title,
    "/Author": "Martial Games",
    "/Subject": "Technical report on the mathematics in Pulpsaint 1.0.8, derived from its source code",
    "/Keywords": "Pulpsaint, procedural generation, rasterisation, halftone, ordered dither, text layout, determinism",
    "/Creator": "HTML printed with headless Chrome",
})
w.write(dst)
