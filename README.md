# Site Hunter — Inicialização

Detector de oportunidades digitais. Analisa domínios, gera scores, qualifica leads.

## Pré-requisitos

- Python 3.10+
- pip
- Conexão com internet (para DuckDuckGo searches + requests HTTP)

## Instalação

### 1. Navegar para diretório

```bash
cd site-hunter
```

### 2. Criar virtual environment

```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows
```

### 3. Atualizar pip

```bash
python -m pip install --upgrade pip
```

### 4. Instalar dependências

```bash
pip install -r requirements.txt
```

### 5. Instalar Playwright browsers

```bash
python -m playwright install chromium
```

**Se houver erro de dependências do sistema:**

```bash
python -m playwright install-deps
python -m playwright install chromium
```

### 6. Rodar servidor

```bash
cd site-hunter
python app.py
```

Servidor sobe em `http://localhost:5000`

## Uso Rápido

### Scanner (domínio único)

1. Abrir `http://localhost:5000`
2. Colar domínio (ex: `example.com`)
3. Clicar "Iniciar Análise"
4. Ver score + problemas

### Prospecção (múltiplos domínios)

1. Ir para aba "Prospecção"
2. Informar: Segmento + Cidade
3. Clicar "Buscar Oportunidades"
4. Sistema encontra empresas, analisa, ranqueia

Resultado: **Domínios ordenados por Opportunity Score**

### Leads (exportar)

1. Ir para aba "Leads"
2. Clica "Exportar CSV" (para email/CRM)
3. Ou "API JSON" (para Zapier/integrações)

**147 leads qualificados** prontos pra contato

### Dashboard

- Total analisados
- Cards por classificação (Crítica, Ruim, Regular, Boa, Excelente)
- Tabela com histórico completo
- Filtro por domínio/classificação

## Estrutura do Projeto

```
site-hunter/
├── app.py                    # Flask app + rotas API
├── requirements.txt          # Dependências
├── database/
│   └── db.py                 # SQLite models
├── scanner/
│   ├── engine.py             # Orquestrador de scan
│   ├── seo/
│   ├── security/
│   ├── mobile/
│   ├── technology/
│   ├── conversion/
│   ├── scoring/
│   ├── opportunity/
│   ├── performance/
│   ├── screenshot/
│   ├── reporting/            # Smart reports
│   └── export/               # CSV/JSON export
├── lead_discovery/
│   └── searcher.py           # DuckDuckGo scraper
├── static/
│   ├── css/style.css
│   ├── js/app.js
│   └── screenshots/          # Site screenshots
├── templates/
│   └── index.html            # UI
└── site_hunter.db            # SQLite (criado na 1ª execução)
```

## APIs Disponíveis

### Scan

```bash
POST /api/scan
{ "domains": "empresa1.com\nempresa2.com" }
```

Retorna: `type: "single"` (domínio único) ou `type: "batch"` (múltiplos)

### Job Status

```bash
GET /api/job/{job_id}
```

Retorna: `status, phase, done, total, results, errors`

### Discovery

```bash
POST /api/discover
{ "segmento": "contabilidade", "cidade": "recife", "max_results": 20 }
```

### Leads

```bash
GET /api/export/leads          # JSON
GET /api/export/leads/csv      # CSV download
GET /api/export/csv            # Todos os scans
```

### Smart Report

```bash
GET /api/scans/{id}/report
```

Retorna: action plan priorizado por ROI

## Troubleshooting

### Erro: "Port 5000 in use"

```bash
# Matar processo na porta 5000
lsof -ti:5000 | xargs kill -9
# ou usar porta diferente (lida via env var PORT)
PORT=5001 python app.py
```

### Erro: "Playwright browser not found"

```bash
python -m playwright install chromium --with-deps
```

### Erro: "Site inaccessível"

- Verificar conexão internet
- Alguns sites bloqueiam requests sem User-Agent
- WAF/Cloudflare pode retornar página de challenge

### Slow performance

- Primeiro scan leva ~15s (screenshot + HTTP)
- Prospecção: ~10-15s por domínio
- DuckDuckGo: ~2s por query
- Batch: rodam em paralelo em threads

## Dados & Banco

- BD: `site_hunter.db` (SQLite3)
- Limpar: `rm site_hunter.db` (recria vazio)
- Backup: `cp site_hunter.db site_hunter.db.backup`

## Próximos Passos

1. Integrar com Zapier (webhooks)
2. Exportar para Typeform/Active Campaign
3. Adicionar Google Sheets sync
4. Scoring customizado por segmento
5. Dashboard público (demo)

## Ambiente de Produção

Local, com gunicorn:

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

### Docker / Railway

Projeto já tem `Dockerfile` + `railway.json` prontos:

```bash
docker build -t site-hunter .
docker run -p 8080:8080 -v $(pwd)/data:/data site-hunter
```

- Porta padrão no container: `8080` (via `PORT` env var, `railway.json` faz deploy direto do Dockerfile)
- Banco + screenshots persistem em `/data` (montar volume em produção, senão perde tudo no restart)

## Skill para agentes de IA (Claude Code, Codex, Cursor)

O site-hunter também roda como **Agent Skill** (padrão SKILL.md), direto do agente,
sem o servidor Flask:

```bash
./build_skill.sh            # gera dist/site-hunter.zip
cd dist/site-hunter
pip install -r scripts/requirements.txt
python3 scripts/site_hunter.py report exemplo.com.br
python3 scripts/site_hunter.py discover --segment "dentista" --city "Fortaleza" --max 10 --csv --out leads.csv
```

A descoberta usa o **OpenStreetMap** por padrão (grátis, sem chave). Detalhes em
`skill/SKILL.md` e `skill/references/scoring.md`.

## Contato

Issues/dúvidas: abrir issue no GitHub

---

**Site Hunter v1.0** — Máquina de geração de leads
