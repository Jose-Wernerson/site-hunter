# Site Hunter

An agent skill that audits business websites, scores their digital maturity and
ranks them by **opportunity score** so agencies and freelancers can find
prospects who actually need their services.

Works with Claude Code, Codex, Cursor and any agent that can read a `SKILL.md`
and run a Python script. Everything runs locally; no paid API keys required.

## What it checks

Security (HTTPS, SSL, security headers) · SEO (title, description, headings,
robots, sitemap) · Mobile (viewport) · Conversion (contact form, WhatsApp, CTA)
· Technology (CMS detection, outdated versions, exposed admin panels) ·
Core Web Vitals and Lighthouse (optional, with a free `PAGESPEED_API_KEY`).

## Install

```bash
# Claude Code
git clone <this repo> ~/.claude/skills/site-hunter
cd ~/.claude/skills/site-hunter
python3 -m venv .venv && . .venv/bin/activate
pip install -r scripts/requirements.txt
```

Optional, only for `--screenshots` or `--source maps|both`:

```bash
python -m playwright install chromium
```

## Usage

Ask your agent, for example:

- "Audit example.com and tell me what's wrong with it"
- "Find dentists in Recife with weak websites and export a CSV"

Or run the CLI directly:

```bash
python scripts/site_hunter.py report example.com
python scripts/site_hunter.py scan acme.com padaria-x.com.br
python scripts/site_hunter.py discover --segment "dentist" --city "Recife" --max 10 --csv --out leads.csv
```

Output is JSON (or CSV with `--csv`). Text is English by default; use
`--lang pt` for Portuguese. Scoring details: [references/scoring.md](references/scoring.md).

## Discovery sources

OpenStreetMap by default (free, no key; only businesses that list a website on
OSM, so coverage varies by city). Alternatives: `--source duckduckgo`, or
`--source maps|both` (Google Maps via Playwright).

## Responsible use

- Scans are passive: normal page requests plus a few common CMS paths.
- Contact data is only what a company publishes on its own site.
- You are responsible for complying with LGPD, GDPR, CAN-SPAM and the terms of
  any data source when you contact prospects.
- Keep `--max` modest (20 or less) and respect the rate limits of OpenStreetMap,
  DuckDuckGo and Google Maps.

## License

MIT, see [LICENSE](LICENSE).
