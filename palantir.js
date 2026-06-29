'use strict';

// ── Data ────────────────────────────────────────────────
const ENTITIES = [
  { id:'ENT-0041', name:'ALDRICH, M.',   type:'PERSON',   risk:'high',     seen:'2 min ago' },
  { id:'ENT-0088', name:'NEXGEN LLC',    type:'ORG',      risk:'critical', seen:'7 min ago' },
  { id:'ENT-0112', name:'192.168.4.71',  type:'IP',       risk:'medium',   seen:'12 min ago'},
  { id:'ENT-0207', name:'DELTA-7 OP',    type:'EVENT',    risk:'high',     seen:'18 min ago'},
  { id:'ENT-0314', name:'SILVA, P.',     type:'PERSON',   risk:'low',      seen:'31 min ago'},
  { id:'ENT-0401', name:'MERIDIAN CORP', type:'ORG',      risk:'medium',   seen:'45 min ago'},
  { id:'ENT-0502', name:'10.0.0.254',    type:'IP',       risk:'low',      seen:'1 hr ago'  },
];

const LOG_TEMPLATES = [
  ['{id} flagged for anomalous behavior', 'ALERT'],
  ['Connection detected: {id} → {id2}',  'INFO' ],
  ['Geo-location updated for {id}',      'INFO' ],
  ['Alert threshold exceeded: {id}',     'WARN' ],
  ['New document linked to {id}',        'INFO' ],
  ['{id} accessed restricted resource',  'WARN' ],
  ['Pattern match: {id} clusters with {id2}','INFO'],
  ['Automated scan complete on {id}',    'INFO' ],
];

const INTEL_ITEMS = [
  { level:'low',      title:'Routine financial transaction flagged',
    body:'Entity ENT-0041 executed three wire transfers totaling $240,000 to an offshore account in the Cayman Islands within a 48-hour window. Pattern consistent with structured layering.' },
  { level:'high',     title:'Cross-border movement correlated',
    body:'NEXGEN LLC (ENT-0088) personnel crossed three international borders in 72 hours. Travel pattern intersects known nodes of interest in southeastern Europe. Recommend escalation.' },
  { level:'critical', title:'Network intrusion attempt detected',
    body:'IP 192.168.4.71 (ENT-0112) attempted brute-force authentication against secured infrastructure. 1,847 requests in 4 minutes. Source correlates with known threat actor cluster.' },
  { level:'low',      title:'Open-source intelligence update',
    body:'Social media analysis reveals new organizational affiliations for ENT-0314. Three new connections added to graph. Risk score adjusted from 0.18 to 0.24.' },
  { level:'high',     title:'DELTA-7 operational signature observed',
    body:'Behavioral fingerprinting confirms DELTA-7 OP (ENT-0207) methodology in recent incident. Confidence: 87%. Cross-reference with historical pattern repository recommended.' },
];

// ── State ────────────────────────────────────────────────
const activityData = Array.from({ length: 60 }, () => Math.random() * 60 + 10);
let threatScore = 42;
let threatDir   = 1;

// ── Clock ─────────────────────────────────────────────────
function updateClock() {
  const now = new Date();
  document.getElementById('clock').textContent =
    now.toISOString().replace('T', '  ').slice(0, 22) + ' UTC';
}
setInterval(updateClock, 1000);
updateClock();

// ── KPI counters ─────────────────────────────────────────
function animateKPI(id, target) {
  let cur = 0;
  const step = Math.ceil(target / 40);
  const iv = setInterval(() => {
    cur = Math.min(cur + step, target);
    document.getElementById(id).textContent = cur.toLocaleString();
    if (cur >= target) clearInterval(iv);
  }, 30);
}
animateKPI('kpi-entities', 14392);
animateKPI('kpi-alerts',   7);
animateKPI('kpi-events',   284);
animateKPI('kpi-sources',  31);

// ── Activity Chart ────────────────────────────────────────
const actCanvas = document.getElementById('activityChart');
const actCtx    = actCanvas.getContext('2d');

function drawActivity() {
  const W = actCanvas.offsetWidth;
  const H = 140;
  actCanvas.width  = W;
  actCanvas.height = H;
  actCtx.clearRect(0, 0, W, H);

  const step = W / (activityData.length - 1);
  const max  = Math.max(...activityData);

  // Grid lines
  actCtx.strokeStyle = 'rgba(30,45,74,0.6)';
  actCtx.lineWidth   = 1;
  for (let i = 0; i < 5; i++) {
    const y = (H / 4) * i;
    actCtx.beginPath(); actCtx.moveTo(0, y); actCtx.lineTo(W, y); actCtx.stroke();
  }

  // Fill gradient
  const grad = actCtx.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, 'rgba(0,212,255,0.25)');
  grad.addColorStop(1, 'rgba(0,212,255,0.01)');

  actCtx.beginPath();
  activityData.forEach((v, i) => {
    const x = i * step;
    const y = H - (v / max) * (H - 10) - 4;
    i === 0 ? actCtx.moveTo(x, y) : actCtx.lineTo(x, y);
  });
  actCtx.lineTo(W, H); actCtx.lineTo(0, H);
  actCtx.closePath();
  actCtx.fillStyle = grad;
  actCtx.fill();

  // Line
  actCtx.beginPath();
  activityData.forEach((v, i) => {
    const x = i * step;
    const y = H - (v / max) * (H - 10) - 4;
    i === 0 ? actCtx.moveTo(x, y) : actCtx.lineTo(x, y);
  });
  actCtx.strokeStyle = '#00d4ff';
  actCtx.lineWidth   = 2;
  actCtx.shadowColor = '#00d4ff';
  actCtx.shadowBlur  = 6;
  actCtx.stroke();
  actCtx.shadowBlur  = 0;
}

function tickActivity() {
  activityData.shift();
  activityData.push(Math.random() * 80 + 10);
  drawActivity();
}
drawActivity();
setInterval(tickActivity, 800);
window.addEventListener('resize', drawActivity);

// ── Threat Gauge ─────────────────────────────────────────
const gaugeCanvas = document.getElementById('threatGauge');
const gaugeCtx    = gaugeCanvas.getContext('2d');

function drawGauge(pct) {
  const W = 160, H = 160, cx = 80, cy = 90, r = 64;
  gaugeCtx.clearRect(0, 0, W, H);

  const startA = Math.PI;
  const endA   = 2 * Math.PI;

  // Track
  gaugeCtx.beginPath();
  gaugeCtx.arc(cx, cy, r, startA, endA);
  gaugeCtx.strokeStyle = '#1e2d4a';
  gaugeCtx.lineWidth   = 12;
  gaugeCtx.lineCap     = 'round';
  gaugeCtx.stroke();

  // Arc color
  const color = pct < 30 ? '#4ade80' : pct < 60 ? '#fbbf24' : pct < 80 ? '#f97316' : '#ff4444';

  gaugeCtx.beginPath();
  gaugeCtx.arc(cx, cy, r, startA, startA + (endA - startA) * (pct / 100));
  gaugeCtx.strokeStyle = color;
  gaugeCtx.lineWidth   = 12;
  gaugeCtx.lineCap     = 'round';
  gaugeCtx.shadowColor = color;
  gaugeCtx.shadowBlur  = 12;
  gaugeCtx.stroke();
  gaugeCtx.shadowBlur  = 0;
}

function tickThreat() {
  threatScore += threatDir * (Math.random() * 2);
  if (threatScore > 85 || threatScore < 15) threatDir *= -1;
  threatScore = Math.max(5, Math.min(95, threatScore));
  drawGauge(threatScore);
  document.getElementById('threatScore').textContent = Math.round(threatScore) + '%';
  const levels = [
    [30, 'LOW', 'green'], [60, 'MODERATE', 'yellow'], [80, 'HIGH', 'orange'], [Infinity, 'CRITICAL', 'red']
  ];
  const [, label] = levels.find(([t]) => threatScore < t);
  document.getElementById('threatValue').textContent = label;
  document.querySelectorAll('.tl').forEach(el => el.classList.remove('active'));
  const match = [...document.querySelectorAll('.tl')].find(el => el.textContent === label);
  if (match) match.classList.add('active');
}
drawGauge(42);
setInterval(tickThreat, 2000);

// ── Entity Table ──────────────────────────────────────────
function renderTable() {
  const tbody = document.getElementById('entityTable');
  tbody.innerHTML = ENTITIES.map(e => `
    <tr>
      <td style="color:var(--text-dim)">${e.id}</td>
      <td>${e.name}</td>
      <td style="color:var(--accent);font-size:10px;letter-spacing:1px">${e.type}</td>
      <td><span class="risk-pill risk-${e.risk}">${e.risk.toUpperCase()}</span></td>
      <td style="color:var(--text-dim)">${e.seen}</td>
    </tr>`).join('');
}
renderTable();

// ── Event Log ─────────────────────────────────────────────
const logFeed = document.getElementById('logFeed');
const MAX_LOG = 30;

function randEntity() { return ENTITIES[Math.floor(Math.random() * ENTITIES.length)]; }

function addLog() {
  const [tmpl, level] = LOG_TEMPLATES[Math.floor(Math.random() * LOG_TEMPLATES.length)];
  const e1 = randEntity(), e2 = randEntity();
  const msg = tmpl.replace('{id}', e1.id).replace('{id2}', e2.id);
  const now  = new Date().toTimeString().slice(0, 8);

  const el = document.createElement('div');
  el.className = 'log-entry';
  el.innerHTML = `
    <span class="log-time">${now}</span>
    <span class="log-level ${level}">${level}</span>
    <span class="log-msg">${msg}</span>`;

  logFeed.prepend(el);
  while (logFeed.children.length > MAX_LOG) logFeed.lastChild.remove();
}
for (let i = 0; i < 8; i++) addLog();
setInterval(addLog, 1800);

// ── Intel Feed ────────────────────────────────────────────
function renderIntel() {
  const feed = document.getElementById('intelFeed');
  feed.innerHTML = INTEL_ITEMS.map(item => `
    <div class="intel-card ${item.level}">
      <div class="intel-meta">
        <span style="color:${item.level === 'critical' ? 'var(--red)' : item.level === 'high' ? 'var(--orange)' : 'var(--accent)'}">${item.level.toUpperCase()}</span>
        <span>${new Date(Date.now() - Math.random()*3600000).toISOString().slice(0,19).replace('T',' ')}</span>
        <span>CONFIDENCE: ${Math.floor(70 + Math.random()*28)}%</span>
      </div>
      <div class="intel-title">${item.title}</div>
      <div class="intel-body">${item.body}</div>
    </div>`).join('');
}
renderIntel();

// ── Network Graph ─────────────────────────────────────────
const netCanvas = document.getElementById('networkCanvas');
const netCtx    = netCanvas.getContext('2d');

const COLORS = { PERSON:'#00d4ff', ORG:'#4ade80', IP:'#fbbf24', EVENT:'#f97316' };

const nodes = ENTITIES.map((e, i) => ({
  ...e,
  x: 200 + Math.random() * 600,
  y: 80  + Math.random() * 400,
  vx: (Math.random() - 0.5) * 0.4,
  vy: (Math.random() - 0.5) * 0.4,
  r: e.risk === 'critical' ? 22 : e.risk === 'high' ? 18 : 14,
}));

const edges = [
  [0,1],[0,3],[1,2],[1,4],[2,5],[3,5],[4,6],[1,6],[0,5]
];

function resizeNetCanvas() {
  netCanvas.width  = netCanvas.offsetWidth;
  netCanvas.height = netCanvas.offsetHeight;
}
resizeNetCanvas();
window.addEventListener('resize', resizeNetCanvas);

function drawNetwork() {
  const W = netCanvas.width, H = netCanvas.height;
  netCtx.clearRect(0, 0, W, H);

  // Edges
  netCtx.lineWidth = 1;
  edges.forEach(([a, b]) => {
    const na = nodes[a], nb = nodes[b];
    netCtx.beginPath();
    netCtx.moveTo(na.x, na.y);
    netCtx.lineTo(nb.x, nb.y);
    netCtx.strokeStyle = 'rgba(30,45,74,0.8)';
    netCtx.stroke();

    // Pulse dot along edge
    const t   = (Date.now() % 3000) / 3000;
    const px  = na.x + (nb.x - na.x) * t;
    const py  = na.y + (nb.y - na.y) * t;
    netCtx.beginPath();
    netCtx.arc(px, py, 2.5, 0, Math.PI * 2);
    netCtx.fillStyle = '#00d4ff';
    netCtx.fill();
  });

  // Nodes
  nodes.forEach(n => {
    const c = COLORS[n.type] || '#aaa';

    netCtx.beginPath();
    netCtx.arc(n.x, n.y, n.r + 4, 0, Math.PI * 2);
    netCtx.fillStyle = 'rgba(0,0,0,0.0)';
    netCtx.strokeStyle = c + '33';
    netCtx.lineWidth = 6;
    netCtx.stroke();

    netCtx.beginPath();
    netCtx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
    netCtx.fillStyle = c + '22';
    netCtx.strokeStyle = c;
    netCtx.lineWidth = 2;
    netCtx.shadowColor = c;
    netCtx.shadowBlur  = 12;
    netCtx.fill();
    netCtx.stroke();
    netCtx.shadowBlur  = 0;

    netCtx.fillStyle    = '#c8d8f0';
    netCtx.font         = '10px Courier New';
    netCtx.textAlign    = 'center';
    netCtx.textBaseline = 'middle';
    netCtx.fillText(n.id.replace('ENT-',''), n.x, n.y);

    netCtx.fillStyle    = '#4a6080';
    netCtx.font         = '9px Courier New';
    netCtx.fillText(n.name.slice(0, 10), n.x, n.y + n.r + 10);
  });

  // Drift
  nodes.forEach(n => {
    n.x += n.vx; n.y += n.vy;
    const W2 = W, H2 = H;
    if (n.x < n.r || n.x > W2 - n.r) n.vx *= -1;
    if (n.y < n.r || n.y > H2 - n.r) n.vy *= -1;
  });

  requestAnimationFrame(drawNetwork);
}
drawNetwork();

// ── Query Console ─────────────────────────────────────────
const QUERY_RESULTS = {
  default: ENTITIES.filter(e => ['high','critical'].includes(e.risk)),
  all:     ENTITIES,
};

document.getElementById('runQueryBtn').addEventListener('click', runQuery);
document.getElementById('queryInput').addEventListener('keydown', e => {
  if (e.key === 'Enter') runQuery();
});

document.getElementById('searchBtn').addEventListener('click', () => {
  const q = document.getElementById('searchInput').value.trim();
  if (q) {
    switchPanel('query');
    document.getElementById('queryInput').value = `SELECT * FROM entities WHERE name LIKE '%${q}%'`;
    runQuery();
  }
});

function runQuery() {
  const q = document.getElementById('queryInput').value.trim().toLowerCase();
  const out = document.getElementById('queryResults');
  out.innerHTML = '<div style="color:var(--accent);margin-bottom:8px">Executing query...</div>';

  setTimeout(() => {
    const matches = q.includes('risk > 0.7') || q.includes('risk=high') || (!q.includes('limit') && !q.includes('like'))
      ? QUERY_RESULTS.default
      : ENTITIES.filter(e => {
          const search = q.replace(/.*like\s*'%?/,'').replace(/%?'.*/,'');
          return e.name.toLowerCase().includes(search) || e.id.toLowerCase().includes(search) || e.type.toLowerCase().includes(search);
        });

    if (!matches.length) {
      out.innerHTML = '<div style="color:var(--text-dim)">No results found.</div>';
      return;
    }

    out.innerHTML = matches.map(e => `
      <div class="query-line">
        <span>${e.id}</span>  |  ${e.name.padEnd(16)}  |  ${e.type.padEnd(8)}  |  <span class="risk-pill risk-${e.risk}">${e.risk.toUpperCase()}</span>  |  Last seen: ${e.seen}
      </div>`).join('') +
      `<div class="query-summary">${matches.length} row(s) returned  |  query time: ${Math.floor(Math.random()*80+12)}ms</div>`;
  }, 300);
}

// ── Nav Tabs ──────────────────────────────────────────────
function switchPanel(name) {
  document.querySelectorAll('.panel-group').forEach(p => p.classList.add('hidden'));
  document.getElementById('panel-' + name).classList.remove('hidden');
  document.querySelectorAll('.nav-item').forEach(li => li.classList.remove('active'));
  document.querySelector(`.nav-item[data-panel="${name}"]`).classList.add('active');
  if (name === 'network') { resizeNetCanvas(); }
}

document.querySelectorAll('.nav-item').forEach(li => {
  li.addEventListener('click', () => switchPanel(li.dataset.panel));
});
