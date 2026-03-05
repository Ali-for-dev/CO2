/* ═══════════════════════════════════════════════════════════════
   Green-IT Dashboard — app.js
   WebSocket client + Charts + Lighthouse Audit UI
   ═══════════════════════════════════════════════════════════════ */

const API_BASE = "http://localhost:8000";
const WS_URL = "ws://localhost:8000/ws/metrics";

// ── Historique (60 points × 2s = 2 min) ───────────────────────
const MAX_POINTS = 60;
const history = {
    labels: [],
    cpu: [],
    co2: [],
    powerCpu: [],
    powerRam: [],
    powerNet: [],
};

// ── Alertes affichées ─────────────────────────────────────────
let displayedAlerts = [];

// ══════════════════════════════════════════════════════════════
// CHARTS
// ══════════════════════════════════════════════════════════════

const chartDefaults = {
    responsive: true,
    animation: { duration: 400 },
    interaction: { mode: 'index', intersect: false },
    plugins: { legend: { labels: { color: 'rgba(240,253,244,0.6)', font: { family: 'Inter', size: 11 } } } },
    scales: {
        x: {
            ticks: { color: 'rgba(240,253,244,0.35)', maxTicksLimit: 8, font: { size: 10 } },
            grid: { color: 'rgba(255,255,255,0.04)' },
        },
        y: {
            ticks: { color: 'rgba(240,253,244,0.45)', font: { size: 10 } },
            grid: { color: 'rgba(255,255,255,0.06)' },
            beginAtZero: true,
        },
    },
};

// Graphique principal CPU + CO₂
const ctxMain = document.getElementById('chartMain').getContext('2d');
const chartMain = new Chart(ctxMain, {
    type: 'line',
    data: {
        labels: [],
        datasets: [
            {
                label: 'CPU (%)',
                data: [],
                borderColor: '#22d3ee',
                backgroundColor: 'rgba(34,211,238,0.08)',
                borderWidth: 2,
                pointRadius: 0,
                fill: true,
                tension: 0.4,
                yAxisID: 'yCpu',
            },
            {
                label: 'CO₂ (g/h)',
                data: [],
                borderColor: '#4ade80',
                backgroundColor: 'rgba(74,222,128,0.08)',
                borderWidth: 2,
                pointRadius: 0,
                fill: true,
                tension: 0.4,
                yAxisID: 'yCo2',
            },
        ],
    },
    options: {
        ...chartDefaults,
        scales: {
            x: chartDefaults.scales.x,
            yCpu: {
                type: 'linear', position: 'left',
                ticks: { color: '#22d3ee', font: { size: 10 } },
                grid: { color: 'rgba(255,255,255,0.06)' },
                min: 0, max: 100,
            },
            yCo2: {
                type: 'linear', position: 'right',
                ticks: { color: '#4ade80', font: { size: 10 } },
                grid: { drawOnChartArea: false },
                beginAtZero: true,
            },
        },
    },
});

// Graphique puissance
const ctxPower = document.getElementById('chartPower').getContext('2d');
const chartPower = new Chart(ctxPower, {
    type: 'line',
    data: {
        labels: [],
        datasets: [
            {
                label: 'CPU (W)',
                data: [],
                borderColor: '#facc15',
                backgroundColor: 'rgba(250,204,21,0.07)',
                borderWidth: 2, pointRadius: 0, fill: true, tension: 0.4,
            },
            {
                label: 'RAM (W)',
                data: [],
                borderColor: '#60a5fa',
                backgroundColor: 'rgba(96,165,250,0.07)',
                borderWidth: 2, pointRadius: 0, fill: true, tension: 0.4,
            },
            {
                label: 'Réseau (W)',
                data: [],
                borderColor: '#fb923c',
                backgroundColor: 'rgba(251,146,60,0.07)',
                borderWidth: 2, pointRadius: 0, fill: true, tension: 0.4,
            },
        ],
    },
    options: chartDefaults,
});

function pushToChart(time, cpu, co2, pCpu, pRam, pNet) {
    const timeStr = new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

    [chartMain, chartPower].forEach(c => {
        if (c.data.labels.length >= MAX_POINTS) c.data.labels.shift();
        c.data.labels.push(timeStr);
    });

    // Main chart
    const ds0 = chartMain.data.datasets[0];
    const ds1 = chartMain.data.datasets[1];
    if (ds0.data.length >= MAX_POINTS) ds0.data.shift();
    if (ds1.data.length >= MAX_POINTS) ds1.data.shift();
    ds0.data.push(cpu);
    ds1.data.push(co2);

    // Power chart
    [chartPower.data.datasets[0], chartPower.data.datasets[1], chartPower.data.datasets[2]]
        .forEach((ds, i) => {
            if (ds.data.length >= MAX_POINTS) ds.data.shift();
        });
    chartPower.data.datasets[0].data.push(pCpu);
    chartPower.data.datasets[1].data.push(pRam);
    chartPower.data.datasets[2].data.push(pNet);

    chartMain.update('none');
    chartPower.update('none');
}

// ══════════════════════════════════════════════════════════════
// DOM UPDATES
// ══════════════════════════════════════════════════════════════

function updateMetricCards(d) {
    const { metrics, energy, score, alerts } = d;

    // ── Score badge ──────────────────────────────────────────
    const scoreEl = document.getElementById('scoreLetter');
    const badgeEl = document.getElementById('scoreBadge');
    const co2El = document.getElementById('scoreCo2');
    const lblEl = document.getElementById('scoreLabel');

    scoreEl.textContent = score.grade;
    scoreEl.style.color = score.color;
    badgeEl.style.borderColor = score.color + '66';
    badgeEl.style.boxShadow = `0 0 24px ${score.color}22`;
    co2El.textContent = `${score.co2_g_per_h.toFixed(1)} gCO₂/h`;
    lblEl.textContent = score.label;

    // ── CPU card ─────────────────────────────────────────────
    document.getElementById('cpuPct').textContent = `${metrics.cpu_pct.toFixed(1)}%`;
    document.getElementById('cpuFreq').textContent = `${metrics.cpu_freq_mhz.toFixed(0)} MHz · ${metrics.cpu_cores} cœurs`;
    animBar('cpuBar', metrics.cpu_pct, metrics.cpu_pct);
    setCardBadge('cpuBadge', metrics.cpu_pct, 70, 90, '%');

    // ── RAM card ─────────────────────────────────────────────
    document.getElementById('ramPct').textContent = `${metrics.ram_pct.toFixed(1)}%`;
    document.getElementById('ramUsed').textContent = `${metrics.ram_used_gb.toFixed(1)} / ${metrics.ram_total_gb.toFixed(1)} Go utilisé`;
    animBar('ramBar', metrics.ram_pct, metrics.ram_pct);
    setCardBadge('ramBadge', metrics.ram_pct, 75, 90, '%');

    // ── Power card ───────────────────────────────────────────
    document.getElementById('powerWatts').textContent = `${energy.power_pue_w.toFixed(0)} W`;
    document.getElementById('powerBreakdown').textContent = `PUE × ${(energy.power_pue_w / energy.power_total_w).toFixed(2)} = ${energy.power_total_w.toFixed(0)} W base`;
    setCardBadge('powerBadge', energy.power_pue_w, 120, 200, 'W');

    const maxPower = 150;
    setMiniBar('pbarCpu', energy.power_cpu_w, maxPower);
    setMiniBar('pbarRam', energy.power_ram_w, maxPower);
    setMiniBar('pbarBase', energy.power_base_w, maxPower);

    // ── CO₂ card ─────────────────────────────────────────────
    document.getElementById('co2Now').textContent = `${energy.co2_g_per_h.toFixed(2)} g/h`;
    document.getElementById('co2Total').textContent = energy.co2_g_total.toFixed(2);
    document.getElementById('energyTotal').textContent = energy.energy_kwh_total.toFixed(4);

    // ── I/O cards ────────────────────────────────────────────
    document.getElementById('diskWrite').textContent = fmtMbs(metrics.disk_write_mbs);
    document.getElementById('diskRead').textContent = fmtMbs(metrics.disk_read_mbs);
    document.getElementById('netSend').textContent = fmtMbs(metrics.net_sent_mbs);
    document.getElementById('netRecv').textContent = fmtMbs(metrics.net_recv_mbs);

    // ── Charts ───────────────────────────────────────────────
    pushToChart(
        metrics.timestamp,
        metrics.cpu_pct,
        energy.co2_g_per_h,
        energy.power_cpu_w,
        energy.power_ram_w,
        energy.power_net_w
    );

    // ── Alerts ───────────────────────────────────────────────
    renderAlerts(alerts);

    // ── Recommendations ──────────────────────────────────────
    renderRecs(score.recommendations);
}

function animBar(id, pct, raw) {
    const fill = document.getElementById(id);
    fill.style.width = `${Math.min(pct, 100)}%`;
    const hue = 120 - (pct / 100) * 120; // 120 = green → 0 = red
    fill.style.background = `hsl(${hue}, 80%, 55%)`;
}

function setMiniBar(id, value, max) {
    document.getElementById(id).style.width = `${Math.min((value / max) * 100, 100)}%`;
}

function setCardBadge(id, value, warnThr, critThr, unit) {
    const el = document.getElementById(id);
    if (value >= critThr) {
        el.textContent = `${value.toFixed(0)}${unit} CRITIQUE`;
        el.className = 'card-badge visible badge-critical';
    } else if (value >= warnThr) {
        el.textContent = `${value.toFixed(0)}${unit} ATTENTION`;
        el.className = 'card-badge visible badge-warning';
    } else {
        el.textContent = `${value.toFixed(0)}${unit} OK`;
        el.className = 'card-badge visible badge-ok';
    }
}

function fmtMbs(v) {
    if (v >= 1) return `${v.toFixed(2)} Mo/s`;
    if (v >= 0.01) return `${(v * 1024).toFixed(1)} Ko/s`;
    return '< 10 Ko/s';
}

// ── Alerts ───────────────────────────────────────────────────

function renderAlerts(alerts) {
    const list = document.getElementById('alertsList');
    const count = document.getElementById('alertCount');

    if (!alerts || alerts.length === 0) {
        list.innerHTML = '<div class="no-alerts">Aucune alerte — système nominal ✅</div>';
        count.textContent = '0';
        return;
    }

    count.textContent = alerts.length;

    // Garder jusqu'à 20 alertes (les plus récentes en haut)
    const toShow = alerts.slice(0, 20);
    list.innerHTML = toShow.map(a => {
        const t = new Date(a.timestamp * 1000).toLocaleTimeString('fr-FR');
        return `
      <div class="alert-item ${a.level}">
        <span class="alert-msg">${a.message}</span>
        <span class="alert-time">${t}</span>
      </div>`;
    }).join('');
}

function clearAlerts() {
    document.getElementById('alertsList').innerHTML = '<div class="no-alerts">Alertes effacées ✅</div>';
    document.getElementById('alertCount').textContent = '0';
}

// ── Recommendations ───────────────────────────────────────────

function renderRecs(recs) {
    const list = document.getElementById('recsList');
    if (!recs || recs.length === 0) {
        list.innerHTML = '<li>Aucune recommandation active.</li>';
        return;
    }
    list.innerHTML = recs.map(r => `<li>${r}</li>`).join('');
}

// ══════════════════════════════════════════════════════════════
// WEBSOCKET
// ══════════════════════════════════════════════════════════════

let ws = null;
let reconnectTimer = null;

function connectWS() {
    setStatus('Connexion…', false);
    try {
        ws = new WebSocket(WS_URL);

        ws.onopen = () => {
            setStatus('Connecté', true);
            if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null; }
        };

        ws.onmessage = (evt) => {
            try {
                const data = JSON.parse(evt.data);
                if (data.ping) return; // heartbeat
                updateMetricCards(data);
            } catch (e) { console.error('Parse error', e); }
        };

        ws.onclose = () => {
            setStatus('Déconnecté — reconnexion…', false);
            reconnectTimer = setTimeout(connectWS, 3000);
        };

        ws.onerror = () => {
            setStatus('Erreur WebSocket', false, true);
        };
    } catch (e) {
        setStatus('Erreur: ' + e.message, false, true);
        reconnectTimer = setTimeout(connectWS, 5000);
    }
}

function setStatus(text, connected, error = false) {
    document.getElementById('statusText').textContent = text;
    const dot = document.getElementById('statusDot');
    dot.className = 'status-dot' + (connected ? ' connected' : error ? ' error' : '');
}

// ══════════════════════════════════════════════════════════════
// LIGHTHOUSE AUDIT
// ══════════════════════════════════════════════════════════════

async function runAudit() {
    const urlInput = document.getElementById('auditUrl');
    const url = urlInput.value.trim();

    if (!url) { urlInput.focus(); return; }
    if (!url.startsWith('http')) {
        showAuditError('⚠️ Veuillez entrer une URL complète commençant par http:// ou https://');
        return;
    }

    const btn = document.getElementById('btnAudit');
    btn.disabled = true;
    document.getElementById('auditBtnText').textContent = 'Analyse…';
    document.getElementById('auditResult').classList.add('hidden');
    document.getElementById('auditError').classList.add('hidden');
    document.getElementById('auditLoading').classList.remove('hidden');

    try {
        const resp = await fetch(`${API_BASE}/api/lighthouse?url=${encodeURIComponent(url)}`);
        const data = await resp.json();

        if (!resp.ok) {
            showAuditError(data.detail || 'Erreur serveur');
            return;
        }

        renderAuditResult(data);
    } catch (e) {
        showAuditError(`Impossible de contacter le serveur (${e.message}). Vérifiez que le backend est démarré.`);
    } finally {
        btn.disabled = false;
        document.getElementById('auditBtnText').textContent = 'Analyser';
        document.getElementById('auditLoading').classList.add('hidden');
    }
}

function renderAuditResult(d) {
    // Grade
    document.getElementById('auditGrade').textContent = d.grade;
    document.getElementById('auditGrade').style.color = d.color;
    document.getElementById('auditUrl2').textContent = d.url;
    document.getElementById('auditLabel').textContent = d.label;
    document.getElementById('auditLabel').style.color = d.color;

    // LH Scores
    const scoreNames = {
        performance: 'Performance',
        accessibility: 'Accessibilité',
        best_practices: 'Bonnes pratiques',
        seo: 'SEO',
        pwa: 'PWA',
    };
    const grid = document.getElementById('lhScoresGrid');
    grid.innerHTML = Object.entries(d.scores).map(([key, val]) => {
        const color = val >= 90 ? '#22c55e' : val >= 70 ? '#eab308' : '#ef4444';
        return `
      <div class="lh-score-card">
        <div class="lh-score-name">${scoreNames[key] || key}</div>
        <div class="lh-score-num" style="color:${color}">${val}</div>
        <div class="lh-score-bar"><div class="lh-score-fill" style="width:${val}%;background:${color}"></div></div>
      </div>`;
    }).join('');

    // CWV
    const cwv = d.performance_metrics;
    const cwvData = [
        { name: 'FCP', val: `${(cwv.fcp_ms / 1000).toFixed(2)}s`, color: cwv.fcp_ms < 1800 ? '#22c55e' : cwv.fcp_ms < 3000 ? '#eab308' : '#ef4444' },
        { name: 'LCP', val: `${(cwv.lcp_ms / 1000).toFixed(2)}s`, color: cwv.lcp_ms < 2500 ? '#22c55e' : cwv.lcp_ms < 4000 ? '#eab308' : '#ef4444' },
        { name: 'CLS', val: cwv.cls.toFixed(3), color: cwv.cls < 0.1 ? '#22c55e' : cwv.cls < 0.25 ? '#eab308' : '#ef4444' },
        { name: 'TTI', val: `${(cwv.tti_ms / 1000).toFixed(2)}s`, color: cwv.tti_ms < 3800 ? '#22c55e' : cwv.tti_ms < 7300 ? '#eab308' : '#ef4444' },
    ];
    document.getElementById('cwvGrid').innerHTML = cwvData.map(c =>
        `<div class="cwv-card"><div class="cwv-name">${c.name}</div><div class="cwv-val" style="color:${c.color}">${c.val}</div></div>`
    ).join('');

    // CO₂ estimate
    const w = d.weight;
    document.getElementById('co2Estimate').innerHTML = `
    <div><div class="co2-stat-label">Poids total de la page</div><div class="co2-stat-val">${w.total_mb.toFixed(2)} Mo</div></div>
    <div><div class="co2-stat-label">CO₂ par visite</div><div class="co2-stat-val">${(w.co2_per_visit_g * 1000).toFixed(2)} mg</div></div>
    <div><div class="co2-stat-label">CO₂ / 100 000 visites</div><div class="co2-stat-val">${w.co2_100k_visits_g.toFixed(0)} g</div></div>
    <div><div class="co2-stat-label">Intensité France</div><div class="co2-stat-val">52 gCO₂/kWh</div></div>
  `;

    // Recommendations
    document.getElementById('auditRecs').innerHTML = `
    <h3>💡 Recommandations</h3>
    <ul>${d.recommendations.map(r => `<li>${r}</li>`).join('')}</ul>
  `;

    document.getElementById('auditResult').classList.remove('hidden');
}

function showAuditError(msg) {
    const el = document.getElementById('auditError');
    el.textContent = '❌ ' + msg;
    el.classList.remove('hidden');
    document.getElementById('auditLoading').classList.add('hidden');
}

// Audit on Enter key
document.getElementById('auditUrl').addEventListener('keydown', e => {
    if (e.key === 'Enter') runAudit();
});

// ══════════════════════════════════════════════════════════════
// CLOCK
// ══════════════════════════════════════════════════════════════

function updateClock() {
    document.getElementById('clockTime').textContent =
        new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}
setInterval(updateClock, 1000);
updateClock();

// ══════════════════════════════════════════════════════════════
// INIT
// ══════════════════════════════════════════════════════════════
connectWS();
