#!/usr/bin/env python3
"""Rebuild Vridhi's article index, sitemap, hub story lists and llms.txt story list.

Single source of truth: each published article page's Article JSON-LD.
Outputs (all idempotent):
  * articles.json            central index used by the homepage feed
  * sitemap.xml              every indexable page (noindex pages and 404 excluded)
  * hub story lists          crawlable "All stories" lists between VRIDHI:STORIES markers
  * llms.txt                 story list between VRIDHI:LLMS markers
Run from the repository root: python3 scripts/build_article_index.py
"""
import html
import json
import re
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "articles.json"
BASE = "https://vridhi.ink/"
SECTIONS = ("Earth", "Discover", "Originals", "Experiences")
# hub page -> section whose stories it lists (None = all stories)
HUBS = {
    "journal/index.html": None,
    "earth/index.html": "Earth",
    "discover/index.html": "Discover",
    "originals/index.html": "Originals",
    "explore/index.html": "Experiences",
}
SCAN_FOLDERS = ("journal", "originals", "discover", "earth")
SKIP_PARTS = {"briefs"}


class MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.jsonld = []
        self._jsonld = False
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "meta":
            key = attrs.get("property") or attrs.get("name")
            if key and attrs.get("content"):
                self.meta[key.lower()] = attrs["content"].strip()
        elif tag.lower() == "script" and attrs.get("type", "").lower() == "application/ld+json":
            self._jsonld = True
            self._buffer = []

    def handle_data(self, data):
        if self._jsonld:
            self._buffer.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self._jsonld:
            raw = "".join(self._buffer).strip()
            if raw:
                try:
                    self.jsonld.append(json.loads(raw))
                except json.JSONDecodeError:
                    pass
            self._jsonld = False
            self._buffer = []


def walk_json(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_json(child)


def article_object(doc):
    for node in walk_json(doc):
        kinds = node.get("@type", [])
        if isinstance(kinds, str):
            kinds = [kinds]
        if any(k in ("Article", "NewsArticle", "BlogPosting") for k in kinds):
            return node
    return {}


def first_image(value):
    if isinstance(value, list):
        value = value[0] if value else None
    if isinstance(value, dict):
        value = value.get("url") or value.get("contentUrl")
    return value if isinstance(value, str) and value.startswith("https://") else ""


def section_for(path, article, previous):
    section = article.get("articleSection")
    if isinstance(section, list):
        section = next((x for x in section if x in SECTIONS), "")
    if section in SECTIONS:
        return section
    if path.startswith("originals/"):
        return "Originals"
    if path.startswith("earth/"):
        return "Earth"
    if path.startswith("discover/"):
        return "Discover"
    return previous.get("section", "Discover")


def build_index():
    existing = json.loads(INDEX.read_text(encoding="utf-8"))
    previous = {item.get("url", "").strip("/"): item for item in existing.get("articles", []) if item.get("url")}
    merged = dict(previous)
    for folder in SCAN_FOLDERS:
        base = ROOT / folder
        if not base.exists():
            continue
        for page in base.rglob("index.html"):
            rel = page.parent.relative_to(ROOT).as_posix().strip("/")
            if not rel or rel == folder or any(part in SKIP_PARTS for part in Path(rel).parts):
                continue
            text = page.read_text(encoding="utf-8", errors="replace")
            parser = MetadataParser()
            parser.feed(text)
            article = next((a for doc in parser.jsonld if (a := article_object(doc))), {})
            canonical = parser.meta.get("og:url") or article.get("mainEntityOfPage") or article.get("url")
            canonical_path = ""
            if isinstance(canonical, str) and canonical.startswith(BASE):
                canonical_path = canonical.split(BASE, 1)[1].strip("/")
            url = canonical_path or rel
            title = article.get("headline") or parser.meta.get("og:title")
            title = re.sub(r"\s*\|\s*Vridhi$", "", str(title or "")).strip()
            published = article.get("datePublished")
            if not title or not published:
                continue  # never invent dates or publish incomplete records
            old = merged.get(url, {})
            description = article.get("description") or parser.meta.get("og:description") or parser.meta.get("description")
            image = first_image(article.get("image")) or parser.meta.get("og:image") or parser.meta.get("twitter:image") or old.get("image", "")
            section = section_for(url, article, old)
            keywords = article.get("keywords", [])
            if isinstance(keywords, str):
                keywords = [x.strip() for x in keywords.split(",") if x.strip()]
            topic = old.get("topic") or (keywords[0] if keywords else (section if section != "Discover" else "Research"))
            record = {
                "title": title,
                "description": str(description or old.get("description", "")).strip(),
                "image": image,
                "published": str(published)[:10],
                "modified": str(article.get("dateModified") or published)[:10],
                "url": url + "/",
                "section": section,
                "topic": topic,
            }
            if image:
                record["imageAlt"] = parser.meta.get("og:image:alt") or old.get("imageAlt") or title
            merged[url] = record
    articles = sorted(merged.values(), key=lambda item: (item.get("published", ""), item.get("modified", "")), reverse=True)
    payload = {"version": 4, "updated": date.today().isoformat(), "articles": articles}
    new_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    old_text = INDEX.read_text(encoding="utf-8")
    # keep the file byte-identical when only the "updated" date differs
    if re.sub(r'"updated": "[^"]*"', "", old_text) == re.sub(r'"updated": "[^"]*"', "", new_text):
        new_text = old_text
    INDEX.write_text(new_text, encoding="utf-8")
    print(f"Indexed {len(articles)} Vridhi stories.")
    return articles


def is_noindex(text):
    return bool(re.search(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', text, re.I))


def build_sitemap(articles):
    mod = {a["url"].strip("/"): a.get("modified") or a.get("published") for a in articles}
    urls = []
    for page in sorted(ROOT.rglob("index.html")):
        rel = page.parent.relative_to(ROOT).as_posix()
        if rel.startswith((".git", "app", "node_modules", ".github")):
            continue
        if is_noindex(page.read_text(encoding="utf-8", errors="replace")):
            continue
        path = "" if rel == "." else rel
        loc = BASE + (path + "/" if path else "")
        if path == "":
            prio, freq = "1.0", "daily"
        elif path in {"journal", "earth", "discover", "originals", "explore"}:
            prio, freq = "0.8", "daily"
        elif path in mod:
            prio, freq = "0.7", "monthly"
        elif path.startswith("explore/"):
            prio, freq = "0.6", "monthly"
        else:
            prio, freq = "0.4", "yearly"
        urls.append((loc, mod.get(path), freq, prio))
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lm, freq, prio in urls:
        out.append("  <url><loc>%s</loc>%s<changefreq>%s</changefreq><priority>%s</priority></url>"
                   % (loc, f"<lastmod>{lm}</lastmod>" if lm else "", freq, prio))
    out.append("</urlset>\n")
    text = "\n".join(out)
    (ROOT / "sitemap.xml").write_text(text, encoding="utf-8")
    print(f"Sitemap written with {len(urls)} URLs.")


def fmt_date(iso):
    try:
        y, m, d = iso.split("-")
        return f"{int(d)} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(m)-1]} {y}"
    except Exception:
        return iso


def stories_block(articles, section, prefix):
    items = [a for a in articles if section is None or a["section"] == section]
    label = "All stories" if section is None else f"All {section} stories"
    lis = []
    for a in items:
        lis.append(
            f'<li><a href="{prefix}{html.escape(a["url"])}"><strong>{html.escape(a["title"])}</strong></a>'
            f'<span class="story-meta">{html.escape(a["section"].upper())} · {fmt_date(a["published"])}</span>'
            f'<span class="story-desc">{html.escape(a["description"])}</span></li>')
    body = "\n".join(lis) if lis else "<li>New stories are on the way.</li>"
    return (f'<!-- VRIDHI:STORIES:START -->\n<section class="story-index" aria-labelledby="story-index-title">'
            f'<h2 id="story-index-title">{label}</h2><ul>\n{body}\n</ul></section>\n<!-- VRIDHI:STORIES:END -->')


def update_hubs(articles):
    for rel, section in HUBS.items():
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        depth = rel.count("/")
        prefix = "../" * depth
        block = stories_block(articles, section, prefix)
        pat = re.compile(r"<!-- VRIDHI:STORIES:START -->.*?<!-- VRIDHI:STORIES:END -->", re.S)
        if pat.search(text):
            new = pat.sub(lambda m: block, text)
        elif "</main>" in text:
            new = text.replace("</main>", block + "\n</main>", 1)
        else:
            print(f"WARNING: no <main> in {rel}; story list not added")
            continue
        if new != text:
            path.write_text(new, encoding="utf-8")
    print("Hub story lists refreshed.")


def update_llms(articles):
    path = ROOT / "llms.txt"
    if not path.exists():
        return
    lines = ["<!-- VRIDHI:LLMS:START -->", "## All published stories", ""]
    for a in articles:
        lines.append(f"- [{a['section']}] {a['title']}: {BASE}{a['url']} ({a['published']}) {a['description']}")
    lines.append("<!-- VRIDHI:LLMS:END -->")
    block = "\n".join(lines)
    text = path.read_text(encoding="utf-8")
    pat = re.compile(r"<!-- VRIDHI:LLMS:START -->.*?<!-- VRIDHI:LLMS:END -->", re.S)
    new = pat.sub(lambda m: block, text) if pat.search(text) else text.rstrip("\n") + "\n\n" + block + "\n"
    if new != text:
        path.write_text(new, encoding="utf-8")
    print("llms.txt story list refreshed.")


def main():
    articles = build_index()
    build_sitemap(articles)
    update_hubs(articles)
    update_llms(articles)


if __name__ == "__main__":
    main()
