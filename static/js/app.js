/* ===== Result store (avoids JSON-in-onclick quoting issues) ===== */
const _resultStore = {};
let _storeKey = 0;
function storeResult(r) {
  const key = 'r' + (++_storeKey);
  _resultStore[key] = r;
  return key;
}

/* ===== Helpers ===== */

function scoreClass(score) {
  if (score <= 20) return 'green';
  if (score <= 60) return 'yellow';
  if (score <= 80) return 'orange';
  return 'red';
}

function oppClass(score) {
  if (score >= 70) return 'opp-high';
  if (score >= 40) return 'opp-medium';
  return 'opp-low';
}

function badgeClass(c) {
  const map = { 'Excelente': 'green', 'Boa': 'green', 'Regular': 'yellow', 'Ruim': 'orange', 'Crítica': 'red' };
  return map[c] || 'yellow';
}

function scorePill(score) {
  const cls = scoreClass(score);
  return `<span class="score-pill score-${cls}">${score}</span>`;
}

function oppPill(score) {
  if (score == null) return '<span class="opp-pill opp-low">—</span>';
  const cls = oppClass(score);
  return `<span class="opp-pill ${cls}">${score}</span>`;
}

function classificationBadge(c) {
  return `<span class="badge badge-${badgeClass(c)}">${c || '—'}</span>`;
}

function formatDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleDateString('pt-BR') + ' ' + d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
}

function colorVar(cls) {
  return { green: 'var(--green)', yellow: 'var(--yellow)', orange: 'var(--orange)', red: 'var(--red)' }[cls];
}

/* ===== Navigation ===== */

document.querySelectorAll('.nav-link').forEach(link => {
  link.addEventListener('click', e => {
    e.preventDefault();
    const view = link.dataset.view;
    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
    link.classList.add('active');
    document.querySelectorAll('.view').forEach(v => v.classList.add('hidden'));
    document.getElementById(`view-${view}`).classList.remove('hidden');
    if (view === 'dashboard') loadDashboard();
  });
});

/* ===== Global delegated click for .btn-detail ===== */
document.addEventListener('click', e => {
  const btn = e.target.closest('.btn-detail');
  if (!btn) return;
  if (btn.dataset.key) {
    openModal(_resultStore[btn.dataset.key]);
  } else if (btn.dataset.scanId) {
    loadAndOpenModal(Number(btn.dataset.scanId));
  }
});

/* ===== Scanner ===== */

const btnScan = document.getElementById('btn-scan');
const domainsInput = document.getElementById('domains-input');
const progressWrap = document.getElementById('progress-wrap');
const progressLabel = document.getElementById('progress-label');
const progressCount = document.getElementById('progress-count');
const progressBar = document.getElementById('progress-bar');
const resultSingle = document.getElementById('result-single');
const resultBatch = document.getElementById('result-batch');
const batchTbody = document.getElementById('batch-tbody');

btnScan.addEventListener('click', startScan);

function startScan() {
  const raw = domainsInput.value.trim();
  if (!raw) return;

  btnScan.disabled = true;
  btnScan.innerHTML = '<span class="spinner"></span> Analisando...';

  resultSingle.classList.add('hidden');
  resultBatch.classList.add('hidden');
  progressWrap.classList.add('hidden');

  fetch('/api/scan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ domains: raw }),
  })
    .then(r => r.json())
    .then(data => {
      if (data.type === 'single') {
        renderSingleResult(data.result);
        resetBtn(btnScan);
      } else {
        startPolling(data.job_id, data.total);
      }
    })
    .catch(() => {
      alert('Erro ao iniciar análise.');
      resetBtn(btnScan);
    });
}

function resetBtn(btn) {
  btn.disabled = false;
  if (btn.id === 'btn-scan') {
    btn.innerHTML = '<span class="btn-icon">▶</span> Iniciar Análise';
  } else {
    btn.innerHTML = '<span class="btn-icon">🎯</span> Buscar Oportunidades';
  }
}

/* Single domain result */
function renderSingleResult(r) {
  const cls = scoreClass(r.score);
  const key = storeResult(r);
  resultSingle.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:24px; flex-wrap:wrap;">
      <div>
        <div style="font-family:'Courier New',monospace; font-size:18px; font-weight:700; margin-bottom:6px;">${r.domain}</div>
        <div style="color:var(--text-muted); font-size:13px;">${r.title || 'Sem título'}</div>
      </div>
      <div style="display:flex; gap:24px; align-items:flex-start;">
        <div style="text-align:center;">
          <div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.5px;margin-bottom:4px;">Score Técnico</div>
          <div style="font-size:48px; font-weight:800; color:${colorVar(cls)}">${r.score}</div>
          ${classificationBadge(r.classification)}
        </div>
        <div style="text-align:center;">
          <div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.5px;margin-bottom:4px;">Oportunidade</div>
          <div style="font-size:48px; font-weight:800; color:var(--green)">${r.opportunity_score ?? '—'}</div>
        </div>
      </div>
    </div>
    <div style="margin-top:16px;">
      <button class="btn-detail" style="padding:8px 20px;" data-key="${key}">Ver detalhes</button>
    </div>
  `;
  resultSingle.classList.remove('hidden');
}

/* Batch polling */
let _pollInterval = null;

function startPolling(jobId, total) {
  batchTbody.innerHTML = '';
  progressWrap.classList.remove('hidden');
  progressBar.style.width = '0%';
  progressCount.textContent = `0 / ${total}`;
  progressLabel.textContent = 'Analisando domínios...';

  let lastDone = 0;

  _pollInterval = setInterval(() => {
    fetch(`/api/job/${jobId}`)
      .then(r => r.json())
      .then(job => {
        const pct = total > 0 ? Math.round((job.done / total) * 100) : 0;
        progressBar.style.width = pct + '%';
        progressCount.textContent = `${job.done} / ${total}`;

        if (job.results.length > lastDone) {
          const newItems = job.results.slice(lastDone);
          newItems.forEach(r => appendBatchRow(r));
          lastDone = job.results.length;
          resultBatch.classList.remove('hidden');
        }

        if (job.status === 'done') {
          clearInterval(_pollInterval);
          progressLabel.textContent = 'Análise concluída!';
          resetBtn(btnScan);
        }
      })
      .catch(() => {});
  }, 1000);
}

function appendBatchRow(r) {
  const key = storeResult(r);
  const tr = document.createElement('tr');
  tr.innerHTML = `
    <td><span class="domain-link">${r.domain}</span></td>
    <td>${scorePill(r.score)}</td>
    <td>${oppPill(r.opportunity_score)}</td>
    <td>${classificationBadge(r.classification)}</td>
    <td class="cms-text">${r.cms_detected || '—'}</td>
    <td><button class="btn-detail" data-key="${key}">Detalhes</button></td>
  `;
  batchTbody.appendChild(tr);
}

/* ===== Lead Discovery ===== */

const CITIES = {
  br: [
    'São Paulo', 'Rio de Janeiro', 'Brasília', 'Salvador', 'Fortaleza',
    'Belo Horizonte', 'Manaus', 'Curitiba', 'Recife', 'Porto Alegre',
    'Belém', 'Goiânia', 'Florianópolis', 'Maceió', 'Natal', 'Teresina',
    'Campo Grande', 'João Pessoa', 'Aracaju', 'Cuiabá', 'Macapá',
    'Porto Velho', 'Rio Branco', 'Boa Vista', 'Palmas', 'Vitória',
    'São Luís',
  ],
  us: [
    'New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix',
    'Philadelphia', 'San Antonio', 'San Diego', 'Dallas', 'San Jose',
    'Austin', 'Jacksonville', 'Fort Worth', 'Columbus', 'Charlotte',
    'Indianapolis', 'San Francisco', 'Seattle', 'Denver', 'Nashville',
    'Las Vegas', 'Miami', 'Atlanta', 'Portland', 'Boston',
    'Minneapolis', 'Tampa', 'Orlando', 'Sacramento', 'Pittsburgh',
  ],
  pt: [
    'Lisboa', 'Porto', 'Braga', 'Coimbra', 'Aveiro', 'Faro',
    'Setúbal', 'Guimarães', 'Viseu', 'Funchal', 'Ponta Delgada',
    'Leiria', 'Évora', 'Viana do Castelo', 'Castelo Branco',
    'Beja', 'Portalegre', 'Santarém', 'Bragança', 'Vila Real',
  ],
};

const PLACEHOLDERS = {
  br: 'ex: contabilidade, advocacia, clínica',
  us: 'ex: accounting, dental, law firm',
  pt: 'ex: contabilidade, advocacia, clínica',
};

function populateCidades(pais) {
  const datalist = document.getElementById('disc-cidade-list');
  datalist.innerHTML = CITIES[pais].map(c => `<option value="${c}">`).join('');
  document.getElementById('disc-segmento').placeholder = PLACEHOLDERS[pais] || PLACEHOLDERS.br;
  document.getElementById('disc-cidade').value = '';
}

document.getElementById('disc-pais').addEventListener('change', e => populateCidades(e.target.value));
populateCidades('br'); // init

const btnDiscover = document.getElementById('btn-discover');
const discProgressWrap = document.getElementById('disc-progress-wrap');
const discProgressLabel = document.getElementById('disc-progress-label');
const discProgressCount = document.getElementById('disc-progress-count');
const discProgressBar = document.getElementById('disc-progress-bar');
const discResults = document.getElementById('disc-results');
const discTbody = document.getElementById('disc-tbody');
const discResultsTitle = document.getElementById('disc-results-title');

btnDiscover.addEventListener('click', startDiscovery);

function startDiscovery() {
  const segmento = document.getElementById('disc-segmento').value.trim();
  const cidade = document.getElementById('disc-cidade').value.trim();
  const max_results = document.getElementById('disc-max').value;
  const source = document.getElementById('disc-source').value;
  const pais = document.getElementById('disc-pais').value;

  if (!segmento || !cidade) {
    alert('Informe segmento e cidade.');
    return;
  }

  const sourceLabel = source === 'maps' ? 'Google Maps' : source === 'both' ? 'DuckDuckGo + Google Maps' : 'DuckDuckGo';

  btnDiscover.disabled = true;
  btnDiscover.innerHTML = '<span class="spinner"></span> Buscando...';

  discProgressWrap.classList.remove('hidden');
  discProgressBar.style.width = '0%';
  discProgressLabel.textContent = `Buscando empresas no ${sourceLabel}...`;
  discProgressCount.textContent = '';
  discResults.classList.add('hidden');
  discTbody.innerHTML = '';

  fetch('/api/discover', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ segmento, cidade, max_results: Number(max_results), source, pais }),
  })
    .then(r => r.json())
    .then(data => {
      if (data.error) { alert(data.error); resetBtn(btnDiscover); return; }
      pollDiscovery(data.job_id);
    })
    .catch(() => { alert('Erro ao iniciar prospecção.'); resetBtn(btnDiscover); });
}

let _discPollInterval = null;
let _discLastDone = 0;

function pollDiscovery(jobId) {
  _discLastDone = 0;

  _discPollInterval = setInterval(() => {
    fetch(`/api/job/${jobId}`)
      .then(r => r.json())
      .then(job => {
        discProgressLabel.textContent = job.phase || 'Processando...';

        const total = job.total || 0;
        const done = job.done || 0;

        if (total > 0) {
          const pct = Math.round((done / total) * 100);
          discProgressBar.style.width = pct + '%';
          discProgressCount.textContent = `${done} / ${total} analisados`;
        } else {
          discProgressBar.style.width = '10%';
        }

        // Append new results as they come in
        if (job.results.length > _discLastDone) {
          const newItems = job.results.slice(_discLastDone);
          newItems.forEach((r, idx) => appendDiscRow(r, _discLastDone + idx + 1));
          _discLastDone = job.results.length;
          discResults.classList.remove('hidden');
          discResultsTitle.textContent = `Top Oportunidades — ${segmentoLabel()} em ${cidadeLabel()}`;
        }

        if (job.status === 'done') {
          clearInterval(_discPollInterval);
          resetBtn(btnDiscover);
          if (!job.results.length) {
            discProgressLabel.textContent = 'Nenhuma empresa encontrada. Tente outro segmento ou cidade.';
          }
        }
      })
      .catch(() => {});
  }, 1200);
}

function appendDiscRow(r, rank) {
  const key = storeResult(r);
  const rankCls = rank <= 3 ? 'rank-top' : '';
  const tr = document.createElement('tr');
  tr.innerHTML = `
    <td><span class="rank-num ${rankCls}">${rank}</span></td>
    <td><span class="domain-link">${r.domain}</span></td>
    <td>${oppPill(r.opportunity_score)}</td>
    <td>${scorePill(r.score)}</td>
    <td>${classificationBadge(r.classification)}</td>
    <td class="cms-text">${r.cms_detected || '—'}</td>
    <td><button class="btn-detail" data-key="${key}">Detalhes</button></td>
  `;
  discTbody.appendChild(tr);
}

function segmentoLabel() {
  return document.getElementById('disc-segmento').value.trim();
}
function cidadeLabel() {
  return document.getElementById('disc-cidade').value.trim();
}

/* ===== Dashboard ===== */

function loadDashboard() {
  fetch('/api/stats')
    .then(r => r.json())
    .then(s => {
      document.getElementById('stat-total').textContent = s.total;
      document.getElementById('stat-critica').textContent = s.critica;
      document.getElementById('stat-ruim').textContent = s.ruim;
      document.getElementById('stat-regular').textContent = s.regular;
      document.getElementById('stat-boa').textContent = s.boa + s.excelente;
    });
  loadHistory();
}

function loadHistory(search, classification) {
  let url = '/api/scans?';
  if (search) url += `search=${encodeURIComponent(search)}&`;
  if (classification) url += `classification=${encodeURIComponent(classification)}&`;

  fetch(url)
    .then(r => r.json())
    .then(scans => renderHistory(scans));
}

function renderHistory(scans) {
  const tbody = document.getElementById('history-tbody');
  if (!scans.length) {
    tbody.innerHTML = `<tr><td colspan="7"><div class="no-data">Nenhum resultado encontrado.</div></td></tr>`;
    return;
  }
  tbody.innerHTML = scans.map(r => `
    <tr>
      <td><span class="domain-link">${r.domain}</span></td>
      <td>${scorePill(r.score)}</td>
      <td>${oppPill(r.opportunity_score)}</td>
      <td>${classificationBadge(r.classification)}</td>
      <td class="cms-text">${r.cms_detected || '—'}</td>
      <td class="date-text">${formatDate(r.analyzed_at)}</td>
      <td><button class="btn-detail" data-scan-id="${r.id}">Detalhes</button></td>
    </tr>
  `).join('');
}

document.getElementById('btn-filter').addEventListener('click', () => {
  const search = document.getElementById('filter-search').value.trim();
  const cls = document.getElementById('filter-class').value;
  loadHistory(search || undefined, cls || undefined);
});

document.getElementById('filter-search').addEventListener('keydown', e => {
  if (e.key === 'Enter') document.getElementById('btn-filter').click();
});

/* ===== Leads View ===== */

document.getElementById('btn-export-leads-csv').addEventListener('click', () => {
  window.location.href = '/api/export/leads/csv';
});

document.getElementById('btn-export-leads-json').addEventListener('click', () => {
  fetch('/api/export/leads')
    .then(r => r.json())
    .then(data => {
      const json = JSON.stringify(data, null, 2);
      const blob = new Blob([json], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'site-hunter-leads.json';
      a.click();
    });
});

document.getElementById('btn-leads-filter').addEventListener('click', () => {
  const search = document.getElementById('leads-filter-search').value.trim();
  loadLeads(search || undefined);
});

document.getElementById('leads-filter-search').addEventListener('keydown', e => {
  if (e.key === 'Enter') document.getElementById('btn-leads-filter').click();
});

function loadLeads(search) {
  fetch('/api/export/leads')
    .then(r => r.json())
    .then(data => renderLeads(data.leads, search));
}

function renderLeads(leads, filter) {
  const tbody = document.getElementById('leads-tbody');
  let filtered = leads;

  if (filter) {
    filtered = leads.filter(l => l.domain.toLowerCase().includes(filter.toLowerCase()));
  }

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="6"><div class="no-data">Nenhum lead encontrado.</div></td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map(lead => `
    <tr>
      <td><span class="domain-link">${lead.domain}</span></td>
      <td>${oppPill(lead.opportunity_score)}</td>
      <td>${scorePill(lead.technical_score)}</td>
      <td style="font-size:12px;">${lead.contact_email ? `<a href="mailto:${lead.contact_email}" style="color:var(--accent)">${lead.contact_email}</a>` : '—'}</td>
      <td style="font-size:12px;">${lead.contact_phone || '—'}</td>
      <td style="display:flex; gap:4px;">
        ${lead.whatsapp ? `<a href="${lead.whatsapp}" target="_blank" title="WhatsApp" style="color:var(--green);text-decoration:none;font-weight:bold;">💬</a>` : ''}
        ${lead.contact_email ? `<a href="mailto:${lead.contact_email}" title="Email" style="color:var(--accent);text-decoration:none;font-weight:bold;">✉️</a>` : ''}
      </td>
    </tr>
  `).join('');
}

// Load leads when leads view is opened
const observer = new MutationObserver(() => {
  if (!document.getElementById('view-leads').classList.contains('hidden') && !document.getElementById('leads-tbody').innerHTML) {
    loadLeads();
  }
});
observer.observe(document.getElementById('view-leads'), { attributes: true });

/* ===== Modal ===== */

const modalOverlay = document.getElementById('modal-overlay');
document.getElementById('modal-close').addEventListener('click', closeModal);
modalOverlay.addEventListener('click', e => { if (e.target === modalOverlay) closeModal(); });

function closeModal() { modalOverlay.classList.add('hidden'); }

function loadAndOpenModal(id) {
  fetch(`/api/scans/${id}`)
    .then(r => r.json())
    .then(data => openModal(data));
}

function openModal(r) {
  const cls = scoreClass(r.score);

  document.getElementById('modal-domain').textContent = r.domain;
  document.getElementById('modal-meta').textContent = r.title || 'Sem título detectado';

  const scoreEl = document.getElementById('modal-score');
  scoreEl.textContent = r.score;
  scoreEl.style.color = colorVar(cls);

  const classEl = document.getElementById('modal-class');
  classEl.textContent = r.classification;
  classEl.className = `modal-class badge badge-${badgeClass(r.classification)}`;

  const oppEl = document.getElementById('modal-opp-score');
  oppEl.textContent = r.opportunity_score ?? '—';

  // Screenshot
  const screenshotWrap = document.getElementById('modal-screenshot-wrap');
  const screenshotImg = document.getElementById('modal-screenshot');
  if (r.screenshot_path) {
    screenshotImg.src = r.screenshot_path;
    screenshotWrap.classList.remove('hidden');
  } else {
    screenshotWrap.classList.add('hidden');
  }

  // Info grid
  const info = document.getElementById('modal-info');
  info.innerHTML = [
    { label: 'CMS', value: r.cms_detected ? `${r.cms_detected}${r.cms_version ? ' ' + r.cms_version : ''}` : '—' },
    { label: 'Descrição', value: r.description || '—' },
    { label: 'Emails', value: (r.emails || []).join(', ') || '—' },
    { label: 'Telefones', value: (r.phones || []).join(', ') || '—' },
    { label: 'Redes Sociais', value: (r.social_links || []).map(s => s.platform).join(', ') || '—' },
    { label: 'Analisado em', value: formatDate(r.analyzed_at) },
  ].map(item => `
    <div class="info-item">
      <div class="info-item-label">${item.label}</div>
      <div class="info-item-value">${item.value}</div>
    </div>
  `).join('');

  // PageSpeed scores panel
  const psEl = document.getElementById('modal-pagespeed');
  const ps = r.pagespeed_scores || {};
  if (Object.keys(ps).length) {
    const psLabels = {
      performance: 'Performance',
      seo: 'SEO (Google)',
      accessibility: 'Acessibilidade',
      best_practices: 'Boas Práticas',
    };
    const psColor = s => s >= 90 ? 'var(--green)' : s >= 50 ? 'var(--yellow)' : 'var(--red)';
    psEl.innerHTML = `
      <div class="ps-title">Scores Google Lighthouse · Mobile</div>
      <div class="ps-grid">
        ${Object.entries(psLabels).map(([key, label]) => {
          const val = ps[key] ?? null;
          if (val === null) return '';
          return `<div class="ps-card">
            <div class="ps-score" style="color:${psColor(val)}">${val}</div>
            <div class="ps-label">${label}</div>
          </div>`;
        }).join('')}
      </div>
    `;
    psEl.classList.remove('hidden');
  } else {
    psEl.classList.add('hidden');
  }

  // Problems
  const problemsEl = document.getElementById('modal-problems');
  const problems = r.problems || [];
  if (!problems.length) {
    problemsEl.innerHTML = '<div class="no-data" style="padding:24px 0">Nenhum problema encontrado.</div>';
  } else {
    const priorityOrder = { 'Alta': 0, 'Média': 1, 'Baixa': 2 };
    const sorted = [...problems].sort((a, b) => {
      const pa = priorityOrder[a.priority] ?? 3;
      const pb = priorityOrder[b.priority] ?? 3;
      return pa !== pb ? pa - pb : b.score - a.score;
    });
    const priorityClass = p => p === 'Alta' ? 'alta' : p === 'Média' ? 'media' : 'baixa';
    problemsEl.innerHTML = sorted.map(p => `
      <div class="problem-item">
        <div class="problem-score">+${p.score}</div>
        <div class="problem-body">
          <div class="problem-check">
            ${p.check}
            ${p.priority ? `<span class="priority-badge priority-${priorityClass(p.priority)}">${p.priority}</span>` : ''}
          </div>
          ${p.impact ? `<div class="problem-impact">📊 ${p.impact}</div>` : ''}
          <div class="problem-desc">${p.description}</div>
          <div class="problem-suggestion">${p.suggestion}</div>
        </div>
      </div>
    `).join('');
  }

  modalOverlay.classList.remove('hidden');
}
