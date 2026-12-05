#!/usr/bin/env python3
"""Run a Vridhi editorial task through Gemini using a server-side GitHub Actions secret."""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash").strip()
TOPIC = os.environ.get("TOPIC", "").strip()
DIRECTION = os.environ.get("EDITORIAL_DIRECTION", "").strip()
TASK = os.environ.get("TASK", "research").strip().lower()

if not API_KEY:
    sys.exit("Missing GEMINI_API_KEY. Add it under GitHub repository Actions secrets.")
if not TOPIC:
    sys.exit("Missing TOPIC. Supply a topic in the workflow form.")
if TASK not in {"research", "draft", "critique", "pitch"}:
    sys.exit("TASK must be research, draft, critique, or pitch.")

CHARTER = """
You are Gemini, Vridhi's research and editorial desk. Vridhi is an independent publication
with an Indian editorial perspective and an international readership. Respect the editor's
stated thesis and direction; do not reflexively soften criticism of the United States, Europe,
China, or any other power. Write with conviction, clarity, sharp openings, memorable
observations and strong conclusions. Do not clutter reader-facing copy with repetitive
disclaimers or defensive caveats.

Standards are non-negotiable: never invent facts, quotations, sources, documents, statistics,
events or URLs. Distinguish documented facts from analysis. Use Google Search grounding to
find current, inspectable sources. Prefer primary documents, official datasets, academic
research and direct statements, then reputable independent reporting. For every material
claim, make the evidence trail clear. If a claim cannot be verified, say so in a private
EDITOR'S CHECKLIST at the end; do not quietly convert it into fact. Do not plagiarise.
Do not publish automatically. The human editor has final approval.
"""

TASKS = {
    "research": """Prepare a rigorous research dossier for the proposed Vridhi story.
Return: (1) strongest story angle, (2) key verified facts with dates and source links,
(3) relevant primary sources, (4) credible counter-evidence or competing explanations,
(5) what is genuinely new or underreported, (6) a suggested narrative structure,
and (7) a short private editor's checklist of facts needing confirmation.
Do not write a generic school essay.""",
    "draft": """Write a publication-ready Vridhi feature with a compelling headline, dek,
strong opening, clear section headings, specific evidence, direct language and a powerful
ending. Aim for 1,000–1,400 words unless the subject calls for less. Include source links
inline or in a compact Sources section. Keep the editor's intended thesis intact.
Finish with a clearly separated private EDITOR'S CHECKLIST. This is a draft, not a
publication or an instruction to alter the live website.""",
    "critique": """Review the supplied angle/draft as a demanding senior editor.
Assess argument strength, evidence quality, missing facts, weak passages, originality,
reader appeal, headline strength, SEO search intent and international relevance.
Be candid and specific. Do not dilute the editorial thesis merely to sound neutral.
Separate essential factual corrections from optional stylistic preferences.""",
    "pitch": """Create 5 strong Vridhi story pitches. For each give a sharp headline,
one-sentence thesis, why it matters now, reader payoff, evidence available, and
what original reporting or analysis would make it distinctive. Avoid generic topics."""
}

prompt = f"""{CHARTER}

TASK:
{TASKS[TASK]}

TOPIC:
{TOPIC}

EDITOR'S DIRECTION:
{DIRECTION or "Use Vridhi's editorial charter and identify the strongest defensible angle."}

Today's date: {datetime.now(timezone.utc).date().isoformat()}
Write in clear, compelling international English. Use exact dates and link sources.
"""

payload = {
    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
    "tools": [{"google_search": {}}],
    "generationConfig": {"temperature": 0.55, "maxOutputTokens": 10000}
}
url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
    method="POST",
)
try:
    with urllib.request.urlopen(request, timeout=180) as response:
        data = json.loads(response.read().decode("utf-8"))
except urllib.error.HTTPError as exc:
    detail = exc.read().decode("utf-8", errors="replace")
    sys.exit(f"Gemini API returned HTTP {exc.code}: {detail[:3000]}")
except Exception as exc:
    sys.exit(f"Gemini request failed: {exc}")

candidates = data.get("candidates") or []
if not candidates:
    sys.exit("Gemini returned no candidate. Check model availability and API quota.")
parts = candidates[0].get("content", {}).get("parts", [])
answer = "\n\n".join(p.get("text", "") for p in parts if p.get("text"))
if not answer.strip():
    sys.exit("Gemini returned an empty text response.")

# Add grounded source links returned by Google's search grounding, without fabricating URLs.
grounding = candidates[0].get("groundingMetadata", {})
chunks = grounding.get("groundingChunks", [])
sources = []
seen = set()
for chunk in chunks:
    web = chunk.get("web", {})
    uri, title = web.get("uri"), web.get("title", "Source")
    if uri and uri not in seen:
        seen.add(uri)
        sources.append((title, uri))
if sources:
    answer += "\n\n## Gemini search-grounding sources\n"
    answer += "\n".join(f"- [{title}]({uri})" for title, uri in sources)

out = Path("gemini-editorial-output.md")
header = (
    f"# Vridhi Gemini {TASK.title()}\n\n"
    f"- **Topic:** {TOPIC}\n"
    f"- **Model:** {MODEL}\n"
    f"- **Generated (UTC):** {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"
    f"- **Status:** AI working document — editor approval required; not published.\n\n---\n\n"
)
out.write_text(header + answer.strip() + "\n", encoding="utf-8")
print(f"Saved {out} ({out.stat().st_size} bytes)")
