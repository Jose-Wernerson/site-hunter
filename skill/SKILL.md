---
name: site-hunter
description: Scan business websites, score their digital maturity (SEO, security, mobile, conversion, tech stack, Core Web Vitals) and rank them by opportunity score to find agency/freelance prospects. Use when the user wants to audit a site, qualify leads, or find local businesses with weak websites (e.g. "find dentists in Recife with bad sites").
---

# Site Hunter

Site Hunter finds businesses whose websites need work and ranks them by how
likely they are to become clients. Everything runs locally with one Python
script; no paid API keys are required.

## When to use

- "Audit example.com" / "what's wrong with this site?" → `report`
- "Check these 5 domains" → `scan`
- "Find lawyers in Fortaleza with weak websites" / "get me leads" → `discover`

## Setup (first run only)

```bash
pip install -r scripts/requirements.txt
# Optional, only for --screenshots or --source maps/both:
python -m playwright install chromium
```

Optional: set the `PAGESPEED_API_KEY` environment variable (free Google key) to add Core Web Vitals
and Lighthouse audits. Without it those checks are skipped silently.

## Commands

Run from this skill's folder (`cd ~/.claude/skills/site-hunter`, or use absolute paths to `scripts/site_hunter.py`). Output is JSON on stdout; progress goes to stderr.

```bash
# One domain, with a prioritized action plan (quick wins first)
python scripts/site_hunter.py report example.com

# Several domains, ranked by opportunity score
python scripts/site_hunter.py scan acme.com.br padaria-x.com.br clinica-y.com

# Discover businesses by segment + city (OpenStreetMap), scan them, rank them
python scripts/site_hunter.py discover --segment "dentista" --city "Recife" --max 10

# Same, but export a CSV of qualified leads (contact data, WhatsApp link)
python scripts/site_hunter.py discover --segment "advogado" --city "Fortaleza" --csv --out leads.csv
```

Discovery uses OpenStreetMap by default (free, no key; only businesses with a
website registered on OSM, so coverage varies by city). Alternatives:
`--source duckduckgo` (may be blocked by anti-bot) or `--source maps|both`
(Google Maps, needs Playwright).

Useful flags: `--full` (all problems and fields), `--country br|us|pt`,
`--workers N`, `--screenshots`, `--lang en|pt`.

## Reading the results

- `technical_score`: sum of problem penalties. **Higher = worse site.**
  0–20 Excellent · 21–40 Good · 41–60 Fair · 61–80 Poor · 81+ Critical.
- `opportunity_score` (0–100): **higher = better prospect** — a weak site
  plus reachable channels (Instagram, WhatsApp, form, phone, email).
- `top_problems`: the five heaviest issues, each with a fix suggestion.
- `report.quick_wins`: low-effort fixes, good hooks for a sales pitch.

Problem descriptions, suggestions and lead notes are in English by default.
Pass `--lang pt` for the original Portuguese text.
See `references/scoring.md` for the full criteria.

## How to present results

1. Lead with a ranked table: domain, opportunity, classification, top issue.
2. For the top 3 prospects, give 2–3 concrete problems in plain language.
3. Offer a CSV export or a short outreach message per prospect.

## Limits and responsible use

- Sites behind Cloudflare/WAF return a warning instead of HTML checks.
- OpenStreetMap, DuckDuckGo and Google Maps have usage limits; keep `--max`
  modest (≤ 20) and don't run discovery in tight loops.
- Contact data is only what the company publishes on its own site. The user
  is responsible for complying with LGPD/GDPR/CAN-SPAM in any outreach.
- Only scan sites the user has a legitimate reason to evaluate. Scans are
  passive (normal page requests plus a few common CMS paths).
