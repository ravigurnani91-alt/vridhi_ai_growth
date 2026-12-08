#!/usr/bin/env python3
"""Weekly topic finder for Vridhi. Free sources only, no API keys.
Writes docs/topic-ideas.md with trending topics that fit Vridhi's themes.
Sources: Google Trends India (daily trending RSS), Google News India (topic RSS), Wikipedia top-viewed pages.
"""
import datetime, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET, json, os

UA = {"User-Agent": "Mozilla/5.0 (compatible; VridhiTopicFinder/1.0)"}
THEMES = {
    "Earth": ["water", "groundwater", "climate", "pollution", "waste", "river", "monsoon", "drought", "flood",
              "forest", "wildlife", "heatwave", "air quality", "aravalli", "cop", "environment", "cyclone", "agricultur"],
    "Discover": ["history", "temple", "archaeolog", "ancient", "heritage", "fort", "museum", "inscription", "harappan",
                 "dynasty", "science", "isro", "space", "scientist", "discovery", "culture", "festival", "mythology", "cricket"],
    "Originals": ["supreme court", "verdict", "policy", "law", "bill", "explained", "controvers", "dispute", "report", "study", "survey"],
}
SEEDS = ["India history archaeology", "India water groundwater climate", "India heritage temple discovery",
         "India Supreme Court verdict explained", "ISRO science discovery India"]

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()

def trends_in():
    out = []
    try:
        root = ET.fromstring(get("https://trends.google.com/trending/rss?geo=IN"))
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip()
            traffic = ""
            for ch in it:
                if ch.tag.endswith("approx_traffic"):
                    traffic = (ch.text or "").strip()
            if t:
                out.append({"topic": t, "signal": "Google Trends India " + traffic, "source": "trends"})
    except Exception as e:
        print("trends failed:", e)
    return out

def news(seed):
    out = []
    try:
        q = urllib.parse.quote(seed + " when:7d")
        root = ET.fromstring(get(f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"))
        for it in list(root.iter("item"))[:8]:
            t = re.sub(r"\s+-\s+[^-]+$", "", (it.findtext("title") or "").strip())
            if t:
                out.append({"topic": t, "signal": "Google News India, last 7 days", "source": "news"})
    except Exception as e:
        print("news failed:", seed, e)
    return out

def wikipedia():
    out = []
    try:
        d = datetime.date.today() - datetime.timedelta(days=3)
        data = json.loads(get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{d:%Y/%m/%d}"))
        for a in data["items"][0]["articles"][:100]:
            t = a["article"].replace("_", " ")
            if t.startswith(("Main Page", "Special:", "Wikipedia:", "Portal:", "File:")):
                continue
            out.append({"topic": t, "signal": f"Wikipedia {a['views']:,} views", "source": "wikipedia"})
    except Exception as e:
        print("wikipedia failed:", e)
    return out

def score(item):
    t = item["topic"].lower()
    sections = [s for s, kws in THEMES.items() if any(k in t for k in kws)]
    base = {"trends": 3, "news": 2, "wikipedia": 1}[item["source"]]
    return (len(sections) * 2 + base if sections else 0), sections

def main():
    items = trends_in() + wikipedia()
    for s in SEEDS:
        items += news(s)
    seen, ranked = set(), []
    for it in items:
        k = re.sub(r"\W+", " ", it["topic"].lower()).strip()
        if k in seen:
            continue
        seen.add(k)
        sc, secs = score(it)
        if sc:
            ranked.append((sc, secs, it))
    ranked.sort(key=lambda x: -x[0])
    today = datetime.date.today().isoformat()
    lines = [f"# Vridhi topic ideas, {today}", "",
             "Auto-generated weekly from free sources (Google Trends India, Google News India, Wikipedia).",
             "Pick topics, then verify every fact against primary sources before drafting. Contested topics need extra care.", ""]
    if not ranked:
        lines.append("No fitting topics found this run (sources may have been unreachable). Re-run from the Actions tab.")
    for sc, secs, it in ranked[:25]:
        q = urllib.parse.quote(it["topic"])
        lines.append(f"- **{it['topic']}**  \n  Fits: {', '.join(secs)} | {it['signal']} | "
                     f"[search](https://www.google.com/search?q={q}) | [trends](https://trends.google.com/trends/explore?geo=IN&q={q})")
    lines += ["", "## How to read this", "- Trending now: fast news explainers (a 1-2 day window, like Thiruparankundram on 28 Nov).",
              "- Wikipedia and news themes: evergreen explainers that keep bringing search traffic.",
              "- Also check your own Search Console Queries export each month for questions people already ask about Vridhi."]
    os.makedirs("docs", exist_ok=True)
    open("docs/topic-ideas.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("wrote docs/topic-ideas.md with", min(len(ranked), 25), "topics")

if __name__ == "__main__":
    main()
