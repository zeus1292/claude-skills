#!/usr/bin/env python3
"""
Fetch recent papers from arXiv matching a topic.

Usage:
    python fetch_papers.py "retrieval augmented generation" --days 7 --count 10
    python fetch_papers.py "agents" --days 14 --count 20 --category cs.AI,cs.LG

Outputs JSON to stdout: a list of papers with title, authors, abstract,
arxiv_id, pdf_url, and submitted date.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ARXIV_API = "http://export.arxiv.org/api/query"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


def build_query(topic: str, categories: list[str]) -> str:
    """Build an arXiv search query: topic terms within specified categories."""
    # Search title, abstract for the topic
    topic_clean = topic.strip().replace('"', "")
    topic_q = f'(ti:"{topic_clean}" OR abs:"{topic_clean}")'
    cat_q = " OR ".join(f"cat:{c.strip()}" for c in categories)
    return f"{topic_q} AND ({cat_q})"


def fetch_arxiv(query: str, max_results: int = 100) -> str:
    """Hit the arXiv API and return the raw Atom XML response."""
    params = {
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    url = f"{ARXIV_API}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "claude-papers-skill/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def parse_entries(xml_text: str) -> list[dict]:
    """Parse arXiv Atom XML into a list of paper dicts."""
    root = ET.fromstring(xml_text)
    papers = []
    for entry in root.findall("atom:entry", NS):
        arxiv_url = entry.find("atom:id", NS).text.strip()
        arxiv_id = arxiv_url.rsplit("/", 1)[-1]
        # Strip version suffix (e.g. "2401.12345v2" -> "2401.12345")
        arxiv_id_clean = arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id

        title = " ".join(entry.find("atom:title", NS).text.split())
        abstract = " ".join(entry.find("atom:summary", NS).text.split())
        published = entry.find("atom:published", NS).text
        updated = entry.find("atom:updated", NS).text

        authors = [
            a.find("atom:name", NS).text
            for a in entry.findall("atom:author", NS)
        ]

        # Find the PDF link
        pdf_url = None
        for link in entry.findall("atom:link", NS):
            if link.get("title") == "pdf":
                pdf_url = link.get("href")
                break
        if not pdf_url:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id_clean}.pdf"

        # Primary category
        primary_cat = entry.find("arxiv:primary_category", NS)
        category = primary_cat.get("term") if primary_cat is not None else None

        papers.append({
            "arxiv_id": arxiv_id_clean,
            "title": title,
            "authors": authors,
            "abstract": abstract,
            "submitted": published,
            "updated": updated,
            "pdf_url": pdf_url,
            "abs_url": f"https://arxiv.org/abs/{arxiv_id_clean}",
            "primary_category": category,
        })
    return papers


def filter_by_date(papers: list[dict], days: int) -> list[dict]:
    """Keep only papers submitted within the last N days."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    out = []
    for p in papers:
        submitted = datetime.fromisoformat(p["submitted"].replace("Z", "+00:00"))
        if submitted >= cutoff:
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(description="Fetch recent arXiv papers.")
    ap.add_argument("topic", help="Search topic (matched in title/abstract)")
    ap.add_argument("--days", type=int, default=7, help="Lookback window (default 7)")
    ap.add_argument("--count", type=int, default=10, help="Max papers to return (default 10)")
    ap.add_argument(
        "--category",
        default="cs.AI,cs.LG,cs.CL",
        help="Comma-separated arXiv categories (default: cs.AI,cs.LG,cs.CL)",
    )
    args = ap.parse_args()

    categories = [c.strip() for c in args.category.split(",") if c.strip()]
    query = build_query(args.topic, categories)

    # Overfetch then filter by date — arXiv doesn't support date filters directly
    # in the same query reliably, so we sort by submitted desc and trim.
    raw = fetch_arxiv(query, max_results=max(args.count * 5, 50))
    papers = parse_entries(raw)
    papers = filter_by_date(papers, args.days)
    papers = papers[: args.count]

    json.dump({
        "query": args.topic,
        "days": args.days,
        "categories": categories,
        "count_returned": len(papers),
        "papers": papers,
    }, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
