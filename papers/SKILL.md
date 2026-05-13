---
name: papers
description: Fetches recent arXiv research papers on a topic and produces a structured summary. Use whenever the user wants to catch up on recent research, asks "what's new in [field]", requests a paper summary or literature scan, or invokes /papers. Also trigger on phrases like "summarize recent papers", "what did people publish about X this week", "research roundup", or any request to survey academic AI/ML/NLP literature. Spawns parallel subagents (one per paper) to extract Problem Statement, Solution Proposed, Future Work, and Challenges from each, then synthesizes a field-level view across the batch. Defaults to last 7 days, top 10 papers, arXiv categories cs.AI/cs.LG/cs.CL.
---

# Papers: Recent arXiv Research Summarizer

This skill helps the user stay current with academic research by fetching recent
arXiv papers on a topic, extracting structured insights from each in parallel,
and synthesizing a cross-paper view of what the field is exploring.

## When to use this skill

Trigger when the user:
- Invokes `/papers <topic>` (with optional `--days`, `--count`, `--category` flags)
- Asks for recent research, paper summaries, or a literature roundup
- Wants to know "what's new" or "what did people publish" on a topic
- Asks to survey academic work on an AI/ML/NLP concept

If the user asks about a topic *without* explicitly requesting papers (e.g. "explain
sparse retrieval"), prefer a direct answer — only invoke this skill when they want
a paper-grounded view.

## Input parsing

Parse the user's invocation into:
- `topic` (required) — the search query
- `days` (default 7) — lookback window
- `count` (default 10) — number of papers
- `category` (default `cs.AI,cs.LG,cs.CL`) — arXiv categories

Accept natural phrasing too. "summarize the last 14 days of agent papers, give me 5"
→ topic=agents, days=14, count=5.

If the user asks for more than 20 papers, confirm before proceeding — parallel
subagent fan-out at that scale gets expensive.

## Workflow

### Step 1: Fetch the paper list

Run the fetch script. Required arguments: topic. Optional: --days, --count, --category.

```bash
python scripts/fetch_papers.py "<topic>" --days <N> --count <N> --category <cats>
```

This returns JSON with a `papers` array. Each paper has `arxiv_id`, `title`,
`authors`, `abstract`, `submitted`, `pdf_url`, and `abs_url`.

If `count_returned` is 0, tell the user nothing matched and suggest broadening
the topic, the date range, or the categories. Do not proceed to the next step.

If `count_returned` is much smaller than requested, mention it but proceed.

### Step 2: Fan out to parallel subagents

For each paper in the list, spawn a subagent using the Task tool with
`subagent_type: general-purpose`. Launch them all in a single message (multiple
tool calls in one assistant turn) so they run in parallel.

Each subagent gets this prompt template:

> You are extracting structured insights from a single arXiv paper.
>
> Paper: <title>
> arXiv ID: <arxiv_id>
> Authors: <authors joined with commas>
> Abstract: <abstract>
>
> Step 1: Run `python scripts/extract_paper.py <arxiv_id>` to get the paper text.
> If extraction fails or returns very little text, fall back to working from the
> abstract above and note that you did so.
>
> Step 2: Return ONLY a JSON object (no prose, no markdown fences) with this exact shape:
>
> ```
> {
>   "arxiv_id": "<arxiv_id>",
>   "title": "<title>",
>   "problem": "<2-3 sentence Problem Statement: what gap or pain motivates the work>",
>   "solution": "<2-3 sentence Solution Proposed: the method or contribution>",
>   "future_work": "<1-2 sentences on what the authors say is left to do; 'Not stated' if absent>",
>   "challenges": "<1-2 sentences on limitations, failure modes, or open challenges; 'Not stated' if absent>",
>   "extraction_source": "<full_text | abstract_only>"
> }
> ```
>
> Be specific. Avoid generic phrases like "the paper proposes a novel approach" —
> say what the approach actually does. Quote specific numbers, datasets, or
> baselines where the paper provides them.

### Step 3: Aggregate and synthesize

Once all subagents return, parse their JSON outputs. If any returned malformed
JSON, do a best-effort recovery from the text; if recovery fails, skip that
paper and note it in the final output.

Then write a final response with this structure:

```
# Research Roundup: <topic> — last <N> days

## Field Synthesis
<2-4 paragraphs. Identify the main hypotheses or research questions being
explored across this batch. Call out convergent themes, contested claims, and
notable gaps. This is the value-add — not a list of summaries but a "what is
the field actually saying right now" view.>

## Papers

### 1. <Title> <(Authors et al., YYYY-MM-DD)>
[arxiv.org/abs/<id>](<abs_url>) · category: <primary_category>

**Problem:** <from subagent>
**Solution:** <from subagent>
**Future Work:** <from subagent>
**Challenges:** <from subagent>

### 2. ...
```

Sort papers by submission date (newest first), matching the order returned by
the fetch script.

## Style and quality bar

- The Field Synthesis is the highest-leverage section. Spend tokens there.
  Don't just enumerate — connect papers, note where they agree or disagree,
  flag what's missing from this week's batch.
- Per-paper sections should be tight. 2-3 sentences each, no padding.
- If multiple papers explore the same hypothesis, say so in the synthesis.
- If the topic returned papers that aren't really about the topic (arXiv full-text
  search can be noisy), flag the low-relevance ones rather than over-summarizing.
- Output is for terminal reading. Use markdown but keep line lengths reasonable.

## Edge cases

- **PDF extraction fails for a paper:** the subagent falls back to abstract-only.
  The final output's per-paper section is still produced, just thinner. Note
  `extraction_source: abstract_only` in the synthesis if it affected coverage.
- **arXiv API is slow or down:** the fetch script has a 30s timeout. If it fails,
  tell the user and suggest retrying — don't fabricate paper lists.
- **User asks for a topic with no arXiv presence** (e.g. a vendor product name):
  the empty result is the right answer. Suggest reframing the query.
- **Count > 20:** confirm with the user before fanning out.

## Dependencies

Requires `pypdf` for PDF extraction. If missing, the extract script will print
an install hint. Install with:

```bash
pip install pypdf
```

The fetch script uses only Python standard library — no extra deps.
