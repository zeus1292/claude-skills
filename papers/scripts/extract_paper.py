#!/usr/bin/env python3
"""
Fetch and extract text from an arXiv paper PDF.

Usage:
    python extract_paper.py 2401.12345
    python extract_paper.py 2401.12345 --sections abstract,intro,conclusion

Outputs JSON to stdout: {arxiv_id, title?, full_text, char_count}.

Strategy: download the PDF, extract text with pypdf, return either the full
text or a heuristic slice (abstract + intro + conclusion) to keep subagent
context tight. Defaults to a slice — subagents perform better on focused
input than on a 30-page firehose.
"""
import argparse
import io
import json
import re
import sys
import urllib.request


def fetch_pdf(arxiv_id: str) -> bytes:
    """Download the PDF bytes from arxiv.org."""
    url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    req = urllib.request.Request(url, headers={"User-Agent": "claude-papers-skill/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def extract_text(pdf_bytes: bytes) -> str:
    """Extract text from PDF using pypdf. Falls back to empty string on failure."""
    try:
        from pypdf import PdfReader
    except ImportError:
        print("ERROR: pypdf not installed. Run: pip install pypdf", file=sys.stderr)
        sys.exit(2)

    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return "\n\n".join(pages)


SECTION_PATTERNS = {
    "abstract": re.compile(r"\bAbstract\b", re.IGNORECASE),
    "intro": re.compile(r"\b1[\.\s]+Introduction\b|\bIntroduction\b", re.IGNORECASE),
    "conclusion": re.compile(
        r"\b(?:\d+[\.\s]+)?(?:Conclusion|Conclusions|Discussion and Conclusion|Concluding Remarks)\b",
        re.IGNORECASE,
    ),
    "future_work": re.compile(
        r"\b(?:\d+[\.\s]+)?(?:Future Work|Limitations and Future Work|Future Directions)\b",
        re.IGNORECASE,
    ),
    "limitations": re.compile(r"\b(?:\d+[\.\s]+)?Limitations\b", re.IGNORECASE),
    "references": re.compile(r"\bReferences\b", re.IGNORECASE),
}


def slice_sections(text: str, sections: list[str]) -> str:
    """
    Heuristic section extraction. Find section header positions, slice between them.
    For each requested section, return its text up to the next known section header.
    Falls back to first 6000 chars + last 4000 chars if section detection fails.
    """
    # Locate all known section headers and their positions
    matches = []
    for name, pattern in SECTION_PATTERNS.items():
        for m in pattern.finditer(text):
            matches.append((m.start(), name))
    matches.sort()

    if not matches:
        # No headers detected — return head + tail as a fallback
        if len(text) <= 10000:
            return text
        return text[:6000] + "\n\n[... middle truncated ...]\n\n" + text[-4000:]

    # Build a map of section_name -> (start, end) where end is the next header's start
    boundaries = {}
    for i, (pos, name) in enumerate(matches):
        end = matches[i + 1][0] if i + 1 < len(matches) else len(text)
        # If a section appears multiple times, keep the first occurrence
        if name not in boundaries:
            boundaries[name] = (pos, end)

    chunks = []
    for s in sections:
        if s in boundaries:
            start, end = boundaries[s]
            chunks.append(f"=== {s.upper()} ===\n{text[start:end].strip()}")
    if not chunks:
        # Requested sections not found — fall back to head + tail
        return text[:6000] + "\n\n[... middle truncated ...]\n\n" + text[-4000:]
    return "\n\n".join(chunks)


def main():
    ap = argparse.ArgumentParser(description="Extract text from an arXiv paper.")
    ap.add_argument("arxiv_id", help="arXiv ID, e.g. 2401.12345")
    ap.add_argument(
        "--sections",
        default="abstract,intro,conclusion,future_work,limitations",
        help="Comma-separated sections to extract. Use 'all' for full text.",
    )
    ap.add_argument("--max-chars", type=int, default=20000, help="Cap output size")
    args = ap.parse_args()

    pdf_bytes = fetch_pdf(args.arxiv_id)
    full_text = extract_text(pdf_bytes)

    if args.sections.strip().lower() == "all":
        out_text = full_text
    else:
        sections = [s.strip() for s in args.sections.split(",") if s.strip()]
        out_text = slice_sections(full_text, sections)

    if len(out_text) > args.max_chars:
        out_text = out_text[: args.max_chars] + "\n\n[... truncated ...]"

    json.dump({
        "arxiv_id": args.arxiv_id,
        "char_count": len(out_text),
        "text": out_text,
    }, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
