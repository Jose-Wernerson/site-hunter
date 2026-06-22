"""
Export scans to CSV and other formats for CRM/email integration.
"""
import csv
import io
from datetime import datetime


def export_csv(scans: list) -> str:
    """Export scans to CSV (browser download)."""
    if not scans:
        return ""

    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "Domínio",
            "Score Técnico",
            "Oportunidade",
            "Classificação",
            "CMS",
            "Email Principal",
            "Telefone",
            "WhatsApp",
            "Redes Sociais",
            "Análise",
        ],
    )
    writer.writeheader()

    for scan in scans:
        emails = scan.get("emails", [])
        phones = scan.get("phones", [])
        socials = scan.get("social_links", [])

        writer.writerow(
            {
                "Domínio": scan["domain"],
                "Score Técnico": scan["score"],
                "Oportunidade": scan.get("opportunity_score", "—"),
                "Classificação": scan["classification"],
                "CMS": scan.get("cms_detected", "—"),
                "Email Principal": emails[0] if emails else "",
                "Telefone": phones[0] if phones else "",
                "WhatsApp": _extract_whatsapp_link(phones),
                "Redes Sociais": ", ".join(s["platform"] for s in socials) if socials else "",
                "Análise": f"http://localhost:5000/scans/{scan['id']}",
            }
        )

    return output.getvalue()


def export_json(scans: list) -> dict:
    """Export scans to JSON (API)."""
    return {
        "exported_at": datetime.now().isoformat(),
        "total": len(scans),
        "scans": scans,
    }


def export_leads(scans: list) -> list:
    """
    Extract leads-ready data for CRM/email.
    Only high-opportunity prospects.
    """
    leads = []
    for scan in scans:
        # Only export high-opportunity or problematic sites
        opp = scan.get("opportunity_score") or 0
        score = scan.get("score") or 0

        if opp < 40 and score <= 60:
            continue  # Not a good lead

        phones = scan.get("phones", [])
        emails = scan.get("emails", [])

        # Must have at least one contact method
        if not phones and not emails:
            continue

        lead = {
            "domain": scan["domain"],
            "opportunity_score": opp,
            "technical_score": score,
            "contact_email": emails[0] if emails else None,
            "contact_phone": phones[0] if phones else None,
            "whatsapp": _extract_whatsapp(phones),
            "cms": scan.get("cms_detected"),
            "screenshot": scan.get("screenshot_path"),
            "scan_id": scan.get("id"),
            "url": f"https://{scan['domain']}",
        }
        leads.append(lead)

    # Sort by opportunity descending
    leads.sort(key=lambda x: x["opportunity_score"], reverse=True)
    return leads


def _extract_whatsapp_link(phones: list) -> str:
    """Generate WhatsApp link from phone."""
    if not phones:
        return ""
    # Format: +55 XX 9XXXX-XXXX
    phone = phones[0].replace(" ", "").replace("-", "")
    if not phone.startswith("+55"):
        phone = f"+55{phone}"
    return f"https://wa.me/{phone}"


def _extract_whatsapp(phones: list) -> str:
    """Return WhatsApp link."""
    return _extract_whatsapp_link(phones)
