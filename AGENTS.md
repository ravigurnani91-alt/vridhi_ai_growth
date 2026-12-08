# Vridhi: instructions for any AI agent or developer (Claude, ChatGPT/Codex, others)

Site: https://vridhi.ink. Static GitHub Pages site. Work on branch `foundation/vridhi-umbrella` only. Never push to `main`.
Full background: README-VRIDHI.md and docs/.

## Rules
1. Never publish unverified facts. Every claim needs a source linked on the page. State uncertainty plainly on contested topics (history, religion, politics).
2. Keep existing URLs. Do not rename or delete a page without a redirect page and a canonical tag.
3. Every page must have: unique title and meta description, canonical URL, Open Graph tags, one H1, the GA4 tag (G-KP51276K9G), Article JSON-LD, and FAQPage JSON-LD where the page has a FAQ. Schema text must match visible page text.
4. New articles: add the folder with index.html, then let the workflows update articles.json and sitemap.xml. Verify they list the page.
5. Images: only own graphics or properly licensed images (for example Wikimedia Commons) with credit and alt text. Copy to /assets rather than hotlinking.
6. Do not touch `app/` (Next.js prototype, not part of the site). Do not commit secrets.
7. Small commits with clear messages. Check the public page after deployment.
8. Free tools only. The owner will not pay for anything.

## Owner preference
The owner does not edit code. Make the change, commit it, and report plainly what changed and what to check.

## Shared notes
Record what you changed and why in `docs/agent-log.md` (append a dated line) so other agents can continue from it.
