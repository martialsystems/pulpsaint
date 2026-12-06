#!/bin/sh
# Rebuilds the paper end to end from the repository root: HTML (web and print), tagged PDF, metadata.
set -e
python3 tools/paper/build_paper.py
node tools/paper/print_pdf.mjs "$PWD/docs/paper/build/paper-print.html" "$PWD/docs/paper/build/raw.pdf"
python3 tools/paper/finish_pdf.py docs/paper/build/raw.pdf pulpsaint/static/paper/pulpsaint-math.pdf
pdfinfo pulpsaint/static/paper/pulpsaint-math.pdf | egrep "Title|Author|Tagged|Pages|File size"
node tools/paper/check_layout.mjs "$PWD/docs/paper/build/paper-print.html"   # fails if any equation, table or figure overflows the page
