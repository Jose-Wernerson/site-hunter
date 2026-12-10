# Site Hunter scoring

## Technical score (higher = worse)

Each detected problem adds a penalty. The total gives the classification:

| Score | Classification |
|-------|----------------|
| 0–20  | Excellent |
| 21–40 | Good |
| 41–60 | Fair |
| 61–80 | Poor |
| 81+   | Critical |

Checked areas:

- **Security:** HTTPS, SSL validity/expiry, security headers (HSTS, CSP, X-Frame-Options, X-Content-Type-Options)
- **SEO:** title, meta description, H1/H2 headings, robots.txt, sitemap
- **Mobile:** viewport meta tag
- **Conversion:** WhatsApp link, contact form, call-to-action
- **Technology:** CMS detection (WordPress, Wix, etc.), outdated versions,
  exposed admin paths
- **Performance (optional):** Google PageSpeed Insights — Core Web Vitals and
  Lighthouse audits, when `PAGESPEED_API_KEY` is set

A site that is offline (no response, HTTP 404/410/5xx) gets 100 (Critical) and
`site_down: true`. Dead Google free sites (`.negocio.site`, `.business.site`,
shut down by Google in 2024) get a specific message.

## Opportunity score (0–100, higher = better prospect)

| Signal | Points |
|--------|--------|
| Technical score ≥ 61 (bad site) | +40 |
| Technical score 41–60 | +20 |
| Technical score 21–40 | +10 |
| Instagram found | +20 |
| Facebook found | +5 |
| WhatsApp found | +20 |
| Contact form found | +10 |
| Phone found | +10 |
| Email found | +10 |

Capped at 100. Offline sites get a fixed 70: the business clearly needs a site,
and no contacts can be read from a dead page.

The idea: a company with a weak site that is active and
reachable on social/WhatsApp is the easiest to convert.

## Lead export (`--csv`)

Only sites with opportunity ≥ 40 or technical score > 60, and at least one
phone or email, are exported. Columns: domain, opportunity_score,
technical_score, contact_email, contact_phone, whatsapp, cms, screenshot,
scan_id, url.
