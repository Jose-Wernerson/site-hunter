import ssl
import socket
from datetime import datetime
import requests


def check_https(domain: str, base_url: str) -> list:
    """
    Uses base_url (already resolved by engine) to determine HTTPS status.
    Avoids a second request — prevents false positive when site is behind CDN/WAF.
    """
    problems = []
    has_https = base_url.startswith("https://")

    if not has_https:
        problems.append({
            "check": "Segurança - Sem HTTPS",
            "score": 30,
            "description": "Site não possui HTTPS. Dados trafegam sem criptografia.",
            "suggestion": "Instale um certificado SSL. Let's Encrypt oferece certificados gratuitos.",
        })
        return problems

    # Has HTTPS — check SSL certificate expiry
    try:
        ctx = ssl.create_default_context()
        with ctx.wrap_socket(socket.socket(), server_hostname=domain) as s:
            s.settimeout(8)
            s.connect((domain, 443))
            cert = s.getpeercert()
            expire_str = cert["notAfter"]
            expire_date = datetime.strptime(expire_str, "%b %d %H:%M:%S %Y %Z")
            days_left = (expire_date - datetime.utcnow()).days
            if days_left < 0:
                problems.append({
                    "check": "Segurança - SSL Expirado",
                    "score": 20,
                    "description": f"Certificado SSL expirado há {abs(days_left)} dias.",
                    "suggestion": "Renove o certificado SSL imediatamente.",
                })
            elif days_left < 14:
                problems.append({
                    "check": "Segurança - SSL Expirando",
                    "score": 10,
                    "description": f"Certificado SSL expira em {days_left} dias.",
                    "suggestion": "Renove o certificado SSL o quanto antes.",
                })
    except ssl.SSLCertVerificationError:
        problems.append({
            "check": "Segurança - SSL Inválido",
            "score": 20,
            "description": "Certificado SSL inválido ou autoassinado.",
            "suggestion": "Instale um certificado SSL válido (ex: Let's Encrypt, gratuito).",
        })
    except Exception:
        # Can't verify expiry (firewall, timeout) — don't penalize
        pass

    return problems


def check_headers(response: requests.Response) -> list:
    problems = []
    headers = {k.lower(): v for k, v in response.headers.items()}

    if "strict-transport-security" not in headers:
        problems.append({
            "check": "Segurança - HSTS ausente",
            "score": 5,
            "description": "Header Strict-Transport-Security (HSTS) não configurado.",
            "suggestion": "Adicione: Strict-Transport-Security: max-age=31536000; includeSubDomains",
        })

    if "content-security-policy" not in headers and \
       "content-security-policy-report-only" not in headers:
        problems.append({
            "check": "Segurança - CSP ausente",
            "score": 10,
            "description": "Content-Security-Policy não configurado. Site vulnerável a XSS.",
            "suggestion": "Configure uma política CSP restritiva no servidor web.",
        })

    if "x-frame-options" not in headers:
        problems.append({
            "check": "Segurança - X-Frame-Options ausente",
            "score": 5,
            "description": "X-Frame-Options não configurado. Site pode ser embutido em iframes (clickjacking).",
            "suggestion": "Adicione: X-Frame-Options: SAMEORIGIN",
        })

    if "x-content-type-options" not in headers:
        problems.append({
            "check": "Segurança - X-Content-Type-Options ausente",
            "score": 5,
            "description": "X-Content-Type-Options não configurado. Risco de MIME sniffing.",
            "suggestion": "Adicione: X-Content-Type-Options: nosniff",
        })

    return problems
