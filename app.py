import os
import threading
import uuid
from flask import Flask, request, jsonify, render_template, send_file, send_from_directory
from database.db import init_db, save_scan, get_all_scans, get_scan_by_id, get_stats
from scanner.engine import scan_domain
from scanner.reporting.generator import generate_report
from scanner.export.exporter import export_csv, export_leads
from lead_discovery.searcher import search_companies
import io

app = Flask(__name__)
init_db()

# Track running batch jobs: job_id -> {status, total, done, results, errors}
_jobs = {}
_jobs_lock = threading.Lock()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/screenshots/<path:filename>")
def screenshots(filename):
    data_dir = os.environ.get("DATA_DIR", ".")
    return send_from_directory(os.path.join(data_dir, "screenshots"), filename)


@app.route("/api/scan", methods=["POST"])
def api_scan():
    data = request.get_json(force=True)
    domains_raw = data.get("domains", "")

    _raw = [d.strip().lower() for d in domains_raw.replace(",", "\n").splitlines() if d.strip()]
    seen_input: set = set()
    domains = []
    for d in _raw:
        if d not in seen_input:
            seen_input.add(d)
            domains.append(d)
    if not domains:
        return jsonify({"error": "Nenhum domínio informado."}), 400

    if len(domains) == 1:
        # Single domain — respond synchronously
        result = scan_domain(domains[0])
        if "error" in result:
            return jsonify({"error": result["error"]}), 400
        scan_id = save_scan(result)
        result["id"] = scan_id
        return jsonify({"type": "single", "result": result})

    # Multiple domains — run as background job
    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = {"status": "running", "total": len(domains), "done": 0, "results": [], "errors": []}

    thread = threading.Thread(target=_run_batch, args=(job_id, domains), daemon=True)
    thread.start()

    return jsonify({"type": "batch", "job_id": job_id, "total": len(domains)})


def _run_batch(job_id: str, domains: list):
    for domain in domains:
        try:
            result = scan_domain(domain)
            if "error" in result:
                raise ValueError(result["error"])
            scan_id = save_scan(result)
            result["id"] = scan_id
            with _jobs_lock:
                _jobs[job_id]["results"].append(result)
        except Exception as e:
            with _jobs_lock:
                _jobs[job_id]["errors"].append({"domain": domain, "error": str(e)})
        finally:
            with _jobs_lock:
                _jobs[job_id]["done"] += 1

    with _jobs_lock:
        _jobs[job_id]["status"] = "done"


@app.route("/api/job/<job_id>")
def api_job_status(job_id):
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job não encontrado."}), 404
    return jsonify(job)


@app.route("/api/scans")
def api_scans():
    search = request.args.get("search")
    classification = request.args.get("classification")
    min_score = request.args.get("min_score", type=int)
    max_score = request.args.get("max_score", type=int)
    scans = get_all_scans(search=search, classification=classification,
                          min_score=min_score, max_score=max_score)
    return jsonify(scans)


@app.route("/api/scans/<int:scan_id>")
def api_scan_detail(scan_id):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return jsonify({"error": "Scan não encontrado."}), 404
    return jsonify(scan)


@app.route("/api/scans/<int:scan_id>/report")
def api_scan_report(scan_id):
    scan = get_scan_by_id(scan_id)
    if not scan:
        return jsonify({"error": "Scan não encontrado."}), 404
    report = generate_report(scan)
    return jsonify(report)


@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats())


@app.route("/api/export/csv")
def api_export_csv():
    """Export all scans to CSV."""
    scans = get_all_scans()
    csv_data = export_csv(scans)
    return send_file(
        io.BytesIO(csv_data.encode()),
        mimetype="text/csv",
        as_attachment=True,
        download_name="site-hunter-export.csv"
    )


@app.route("/api/export/leads")
def api_export_leads():
    """Export qualified leads as JSON (for Zapier/CRM)."""
    scans = get_all_scans()
    leads = export_leads(scans)
    return jsonify({"total": len(leads), "leads": leads})


@app.route("/api/export/leads/csv")
def api_export_leads_csv():
    """Export qualified leads as CSV."""
    scans = get_all_scans()
    leads = export_leads(scans)

    output = io.StringIO()
    if leads:
        import csv
        writer = csv.DictWriter(output, fieldnames=leads[0].keys())
        writer.writeheader()
        writer.writerows(leads)

    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype="text/csv",
        as_attachment=True,
        download_name="site-hunter-leads.csv"
    )


@app.route("/api/discover", methods=["POST"])
def api_discover():
    data = request.get_json(force=True)
    segmento = data.get("segmento", "").strip()
    cidade = data.get("cidade", "").strip()
    max_results = min(int(data.get("max_results", 20)), 50)
    source = data.get("source", "duckduckgo")
    pais = data.get("pais", "br")
    if source not in ("duckduckgo", "maps", "both"):
        source = "duckduckgo"
    if pais not in ("br", "us", "pt"):
        pais = "br"

    if not segmento or not cidade:
        return jsonify({"error": "Segmento e cidade são obrigatórios."}), 400

    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = {
            "status": "searching",
            "phase": "Buscando empresas...",
            "total": 0,
            "done": 0,
            "results": [],
            "errors": [],
            "domains_found": [],
        }

    thread = threading.Thread(
        target=_run_discovery, args=(job_id, segmento, cidade, max_results, source, pais), daemon=True
    )
    thread.start()

    return jsonify({"job_id": job_id})


def _run_discovery(job_id: str, segmento: str, cidade: str, max_results: int, source: str = "duckduckgo", pais: str = "br"):
    source_labels = {
        "duckduckgo": "DuckDuckGo",
        "maps": "Google Maps",
        "both": "DuckDuckGo + Google Maps",
    }
    with _jobs_lock:
        _jobs[job_id]["phase"] = f"Buscando empresas no {source_labels.get(source, source)}..."

    domains = search_companies(segmento, cidade, max_results, source=source, pais=pais)

    with _jobs_lock:
        _jobs[job_id]["domains_found"] = domains
        _jobs[job_id]["total"] = len(domains)
        _jobs[job_id]["status"] = "scanning"
        _jobs[job_id]["phase"] = f"{len(domains)} empresas encontradas. Analisando sites..."

    if not domains:
        with _jobs_lock:
            _jobs[job_id]["status"] = "done"
            _jobs[job_id]["phase"] = "Nenhuma empresa encontrada."
        return

    # Phase 2: scan each domain
    for domain in domains:
        try:
            result = scan_domain(domain)
            if "error" in result:
                raise ValueError(result["error"])
            scan_id = save_scan(result)
            result["id"] = scan_id
            with _jobs_lock:
                _jobs[job_id]["results"].append(result)
        except Exception as e:
            with _jobs_lock:
                _jobs[job_id]["errors"].append({"domain": domain, "error": str(e)})
        finally:
            with _jobs_lock:
                _jobs[job_id]["done"] += 1

    with _jobs_lock:
        # Sort results by opportunity score descending
        _jobs[job_id]["results"].sort(key=lambda r: r.get("opportunity_score", 0), reverse=True)
        _jobs[job_id]["status"] = "done"
        _jobs[job_id]["phase"] = "Análise concluída!"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
