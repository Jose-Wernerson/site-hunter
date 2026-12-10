#!/usr/bin/env python3
"""
Site Hunter CLI — scan websites, score their digital maturity and rank
prospects by opportunity score. Built for AI agents (Claude Code, Codex,
Cursor...) but works fine by hand.

Commands:
  scan      <domain> [<domain> ...]          Scan one or more domains
  discover  --segment "dentist" --city "Recife"  Find businesses, scan, rank
  report    <domain>                         Scan + prioritized action plan

All output is JSON on stdout (or --out FILE). Use --csv for a CSV lead list.
"""
import argparse
import csv
import io
import json
import os
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed

# Vendored packages (scanner/, lead_discovery/) live next to this file
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

warnings.filterwarnings("ignore")
try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass


def _engine(screenshots: bool):
    from scanner import engine
    if not screenshots:
        engine.take_screenshot = lambda *a, **k: None
    return engine


def _safe_scan(engine, domain: str) -> dict:
    try:
        return engine.scan_domain(domain)
    except Exception as exc:  # never crash the whole batch
        return {"domain": domain, "error": str(exc)}


def scan_many(domains, screenshots=False, workers=4):
    engine = _engine(screenshots)
    results = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(_safe_scan, engine, d): d for d in domains}
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
            print(f"[site-hunter] scanned {res.get('domain')}", file=sys.stderr)
    results.sort(key=lambda r: r.get("opportunity_score", 0) or 0, reverse=True)
    return results


def _compact(result: dict) -> dict:
    """Short view for agents: drop long fields unless --full."""
    if "error" in result:
        return {"domain": result.get("domain"), "error": result["error"]}
    return {
        "domain": result.get("domain"),
        "title": result.get("title"),
        "technical_score": result.get("score"),
        "classification": result.get("classification"),
        "opportunity_score": result.get("opportunity_score") or 0,
        "cms": result.get("cms_detected"),
        "site_down": result.get("site_down", False),
        "emails": result.get("emails", [])[:3],
        "phones": result.get("phones", [])[:3],
        "social_links": result.get("social_links", []),
        "top_problems": [
            {"check": p.get("check"), "score": p.get("score"),
             "suggestion": p.get("suggestion")}
            for p in sorted(result.get("problems", []),
                            key=lambda p: p.get("score", 0), reverse=True)[:5]
        ],
        "total_problems": len(result.get("problems", [])),
    }


def _leads_csv(results, lang="en") -> str:
    from scanner.export.exporter import export_leads
    from scanner.i18n import localize
    leads = export_leads([r for r in results if "error" not in r])
    if not leads:
        return ""
    leads = localize(leads, lang)
    if lang == "en":
        leads = [{("note" if k == "observacao" else k): v for k, v in lead.items()} for lead in leads]
    # Drop columns that only make sense in the web app (always empty here)
    fields = [k for k in leads[0] if any(lead.get(k) not in (None, "") for lead in leads)]
    leads = [{k: lead.get(k) for k in fields} for lead in leads]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields)
    writer.writeheader()
    writer.writerows(leads)
    return out.getvalue()


def _emit(payload, args):
    if args.csv:
        text = _leads_csv(payload if isinstance(payload, list) else payload.get("results", []),
                          args.lang)
    else:
        from scanner.i18n import localize
        text = json.dumps(localize(payload, args.lang), ensure_ascii=False, indent=2, default=str)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"[site-hunter] wrote {args.out}", file=sys.stderr)
    else:
        print(text)


def cmd_scan(args):
    results = scan_many(args.domains, args.screenshots, args.workers)
    if args.csv:
        return _emit(results, args)
    _emit({"results": results if args.full else [_compact(r) for r in results]}, args)


def cmd_discover(args):
    from lead_discovery.searcher import search_companies
    try:
        domains = search_companies(args.segment, args.city, args.max,
                                   source=args.source, pais=args.country)
    except Exception as exc:
        print(f"[site-hunter] search via {args.source} failed: {exc}", file=sys.stderr)
        domains = []
    if not domains and args.source == "duckduckgo":
        print("[site-hunter] nothing from DuckDuckGo, trying OpenStreetMap...", file=sys.stderr)
        try:
            domains = search_companies(args.segment, args.city, args.max,
                                       source="osm", pais=args.country)
        except Exception as exc:
            print(f"[site-hunter] OpenStreetMap failed: {exc}", file=sys.stderr)
    print(f"[site-hunter] found {len(domains)} domains", file=sys.stderr)
    if not domains:
        return _emit({"query": f"{args.segment} {args.city}", "results": []}, args)
    results = scan_many(domains, args.screenshots, args.workers)
    if args.csv:
        return _emit(results, args)
    _emit({
        "query": f"{args.segment} {args.city}",
        "source": args.source,
        "results": results if args.full else [_compact(r) for r in results],
    }, args)


def cmd_report(args):
    from scanner.reporting.generator import generate_report
    result = scan_many([args.domain], args.screenshots, 1)[0]
    if "error" in result:
        return _emit(result, args)
    _emit({"scan": result if args.full else _compact(result),
           "report": generate_report(result)}, args)


def main():
    parser = argparse.ArgumentParser(prog="site_hunter", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--out", help="write output to this file instead of stdout")
    common.add_argument("--csv", action="store_true", help="output a CSV of qualified leads")
    common.add_argument("--full", action="store_true", help="include every problem and field")
    common.add_argument("--screenshots", action="store_true",
                        help="take homepage screenshots (needs Playwright + Chromium)")
    common.add_argument("--lang", choices=["en", "pt"], default="en",
                        help="language of problem descriptions and notes (default en)")
    common.add_argument("--workers", type=int, default=4, help="parallel scans (default 4)")

    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", parents=[common], help="scan one or more domains")
    p_scan.add_argument("domains", nargs="+")
    p_scan.set_defaults(func=cmd_scan)

    p_disc = sub.add_parser("discover", parents=[common], help="find businesses, scan and rank")
    p_disc.add_argument("--segment", required=True, help='business type, e.g. "dentista"')
    p_disc.add_argument("--city", required=True, help='city, e.g. "Recife"')
    p_disc.add_argument("--max", type=int, default=10, help="max domains (default 10)")
    p_disc.add_argument("--source", choices=["osm", "duckduckgo", "maps", "both"], default="osm",
                        help="osm = OpenStreetMap (default, free, no key); "
                             "maps/both need Playwright + Chromium")
    p_disc.add_argument("--country", choices=["br", "us", "pt"], default="br")
    p_disc.set_defaults(func=cmd_discover)

    p_rep = sub.add_parser("report", parents=[common], help="scan + prioritized action plan")
    p_rep.add_argument("domain")
    p_rep.set_defaults(func=cmd_report)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
