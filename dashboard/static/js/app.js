function getLocalDateString(d = new Date()) {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

let currentDate = getLocalDateString();
let currentComputer = '';
let hostComputer = '';
let allSessions = [];
let allRules = [];
let livePollingInterval = null;

document.addEventListener('DOMContentLoaded', () => {
  initDatePicker();
  initEventListeners();
  loadComputers();
  loadData();
  startLivePolling();
});

async function loadComputers() {
  try {
    const res = await fetch('/api/computers');
    if (!res.ok) return;
    const data = await res.json();
    hostComputer = data.current_computer || '';
    const select = document.getElementById('computerPicker');
    if (!select) return;

    const prevVal = select.value;
    select.innerHTML = '<option value="">All Computers</option>' + (data.computers || []).map(c => {
      const label = c.computer_name + (c.is_current ? ' (This PC)' : '');
      return `<option value="${escapeHtml(c.computer_name)}">${escapeHtml(label)}</option>`;
    }).join('');

    if (prevVal && [...select.options].some(o => o.value === prevVal)) {
      select.value = prevVal;
    } else {
      select.value = currentComputer;
    }

    updateComputerBadge();
  } catch (err) {
    console.error('Failed to load computers:', err);
  }
}

function updateComputerBadge() {
  const badge = document.getElementById('thisPcBadge');
  if (!badge) return;
  if (!currentComputer) {
    badge.textContent = hostComputer ? `This PC: ${hostComputer}` : 'All Devices';
    badge.style.display = 'inline-block';
  } else if (currentComputer.toLowerCase() === hostComputer.toLowerCase()) {
    badge.textContent = 'This PC';
    badge.style.display = 'inline-block';
  } else {
    badge.textContent = 'Remote PC';
    badge.style.display = 'inline-block';
  }
}

function initDatePicker() {
  const datePicker = document.getElementById('datePicker');
  datePicker.value = currentDate;
  datePicker.addEventListener('change', (e) => {
    currentDate = e.target.value;
    expandedApps.clear();
    expandedAppContents.clear();
    loadData();
  });

  document.getElementById('todayBtn').addEventListener('click', () => {
    currentDate = getLocalDateString();
    datePicker.value = currentDate;
    expandedApps.clear();
    expandedAppContents.clear();
    loadData();
  });

  const prevBtn = document.getElementById('prevDayBtn');
  if (prevBtn) {
    prevBtn.addEventListener('click', () => shiftDate(-1));
  }

  const nextBtn = document.getElementById('nextDayBtn');
  if (nextBtn) {
    nextBtn.addEventListener('click', () => shiftDate(1));
  }
}

function shiftDate(offsetDays) {
  const parts = currentDate.split('-');
  const dt = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10));
  dt.setDate(dt.getDate() + offsetDays);
  currentDate = getLocalDateString(dt);
  document.getElementById('datePicker').value = currentDate;
  expandedApps.clear();
  expandedAppContents.clear();
  loadData();
}

function initEventListeners() {
  // Computer Selector
  const compPicker = document.getElementById('computerPicker');
  if (compPicker) {
    compPicker.addEventListener('change', (e) => {
      currentComputer = e.target.value;
      updateComputerBadge();
      expandedApps.clear();
      expandedAppContents.clear();
      loadData();
    });
  }

  // Pause / Resume
  document.getElementById('pauseBtn').addEventListener('click', togglePause);

  // Rules Modal
  const modal = document.getElementById('rulesModal');
  document.getElementById('rulesModalBtn').addEventListener('click', () => {
    modal.classList.add('active');
    loadRules();
  });
  document.getElementById('closeRulesBtn').addEventListener('click', () => {
    modal.classList.remove('active');
  });
  document.getElementById('doneRulesBtn').addEventListener('click', () => {
    modal.classList.remove('active');
    loadData();
  });

  // Add rule form
  document.getElementById('addRuleForm').addEventListener('submit', handleAddRule);

  // Reclassify button
  document.getElementById('reclassifyBtn').addEventListener('click', handleReclassify);

  // Search & Filter
  document.getElementById('logSearchInput').addEventListener('input', filterSessionsTable);
  document.getElementById('categoryFilter').addEventListener('change', filterSessionsTable);
}

function startLivePolling() {
  pollLiveStatus();
  livePollingInterval = setInterval(pollLiveStatus, 2500);
}

async function pollLiveStatus() {
  try {
    const res = await fetch('/api/status');
    if (!res.ok) return;
    const status = await res.json();

    // Update Banner
    const appEl = document.getElementById('currentAppName');
    const titleEl = document.getElementById('currentWindowTitle');
    const badgeEl = document.getElementById('currentCategoryBadge');
    const idleEl = document.getElementById('currentIdleText');
    const pill = document.getElementById('liveStatusPill');
    const pillText = document.getElementById('liveStatusText');

    if (status.is_paused) {
      pill.classList.add('paused');
      pillText.textContent = 'Tracking Paused';
      document.getElementById('pauseText').textContent = 'Resume';
      document.getElementById('pauseIcon').textContent = '▶';
    } else {
      pill.classList.remove('paused');
      pillText.textContent = 'Monitoring active window...';
      document.getElementById('pauseText').textContent = 'Pause';
      document.getElementById('pauseIcon').textContent = '⏸';
    }

    if (status.is_afk) {
      appEl.textContent = 'Away / Idle';
      titleEl.innerHTML = `<span>User inactive for ${Math.round(status.idle_seconds)}s</span>`;
      badgeEl.className = 'badge badge-afk';
      badgeEl.textContent = 'Away';
      idleEl.textContent = `${Math.round(status.idle_seconds)}s away`;
    } else {
      const appDisplay = status.app_name || 'Idle / Desktop';
      appEl.textContent = appDisplay;

      // Highlight specific tab or file
      if (status.detail_name) {
        const icon = status.detail_type === 'file' ? '📁' : status.detail_type === 'tab' ? '📑' : '🪟';
        titleEl.innerHTML = `<span class="active-detail-name"><strong>${icon} ${escapeHtml(status.detail_name)}</strong></span>` +
          (status.site_or_project ? ` <span class="active-detail-site">(${escapeHtml(status.site_or_project)})</span>` : '');
      } else {
        titleEl.textContent = status.window_title || 'No Active Window';
      }

      badgeEl.className = `badge badge-${status.category}`;
      badgeEl.textContent = status.category;
      idleEl.textContent = status.idle_seconds > 5 ? `${Math.round(status.idle_seconds)}s idle` : 'Active now';
    }

    // If today is currently selected, refresh metrics softly
    const todayStr = getLocalDateString();
    if (currentDate === todayStr) {
      loadSummary();
    }
  } catch (err) {
    console.error('Error polling status:', err);
  }
}

async function togglePause() {
  try {
    const res = await fetch('/api/control', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'toggle' })
    });
    pollLiveStatus();
  } catch (err) {
    console.error('Failed to toggle pause:', err);
  }
}

async function loadData() {
  const isToday = currentDate === getLocalDateString();
  const pastBadge = document.getElementById('pastDateBadge');
  if (pastBadge) {
    pastBadge.style.display = isToday ? 'none' : 'inline-block';
    pastBadge.textContent = isToday ? '' : `Past Report: ${currentDate}`;
  }
  await Promise.all([loadSummary(), loadTimeline()]);
}

async function loadSummary() {
  try {
    const compParam = currentComputer ? `&computer=${encodeURIComponent(currentComputer)}` : '';
    const res = await fetch(`/api/summary?date=${currentDate}${compParam}`);
    if (!res.ok) return;
    const data = await res.json();
    renderSummary(data);
  } catch (err) {
    console.error('Error loading summary:', err);
  }
}

function renderSummary(data) {
  // Score Ring
  const score = data.productivity_score || 0;
  document.getElementById('scoreValue').textContent = `${score}%`;

  const circle = document.getElementById('scoreRingProgress');
  const circumference = 2 * Math.PI * 54; // r=54 -> 339.29
  const offset = circumference - (score / 100) * circumference;
  circle.style.strokeDashoffset = offset;

  // Score verdict & color
  const verdictEl = document.getElementById('scoreVerdict');
  if (score >= 75) {
    circle.style.stroke = 'var(--color-productive)';
    verdictEl.textContent = 'Excellent Focus Day 🚀';
  } else if (score >= 50) {
    circle.style.stroke = 'var(--accent-blue)';
    verdictEl.textContent = 'Balanced Day ⚖';
  } else if (data.active_seconds === 0) {
    circle.style.stroke = '#30363d';
    verdictEl.textContent = 'No Activity Yet';
  } else {
    circle.style.stroke = 'var(--color-distracting)';
    verdictEl.textContent = 'High Distraction ⚠️';
  }

  // Cards
  document.getElementById('totalTime').textContent = formatSeconds(data.total_seconds);
  document.getElementById('activeTimeSub').textContent = `Active: ${formatSeconds(data.active_seconds)}`;

  document.getElementById('productiveTime').textContent = formatSeconds(data.productive_seconds);
  const prodPct = data.active_seconds > 0 ? Math.round((data.productive_seconds / data.active_seconds) * 100) : 0;
  document.getElementById('productivePercent').textContent = `${prodPct}% of active time`;

  document.getElementById('distractingTime').textContent = formatSeconds(data.distracting_seconds);
  const distPct = data.active_seconds > 0 ? Math.round((data.distracting_seconds / data.active_seconds) * 100) : 0;
  document.getElementById('distractingPercent').textContent = `${distPct}% of active time`;

  document.getElementById('neutralTime').textContent = formatSeconds(data.neutral_seconds);
  document.getElementById('afkTimeSub').textContent = `Away: ${formatSeconds(data.afk_seconds)}`;

  // Top Apps
  renderTopApps(data.top_apps || []);

  // Hourly Breakdown
  renderHourlyChart(data.hourly || []);
}

function getAppIcon(appName) {
  const app = (appName || '').toLowerCase();
  if (app.includes('chrome') || app.includes('edge') || app.includes('firefox') || app.includes('brave')) return '🌐';
  if (app.includes('excel')) return '📊';
  if (app.includes('word') || app.includes('winword')) return '📝';
  if (app.includes('powerpnt') || app.includes('powerpoint')) return '📑';
  if (app.includes('code') || app.includes('devenv') || app.includes('pycharm') || app.includes('idea')) return '💻';
  if (app.includes('terminal') || app.includes('powershell') || app.includes('cmd')) return '⌨️';
  if (app.includes('steam') || app.includes('game')) return '🎮';
  if (app.includes('slack') || app.includes('teams') || app.includes('discord')) return '💬';
  if (app.includes('explorer')) return '📁';
  if (app.includes('figma')) return '🎨';
  if (app.includes('notion') || app.includes('obsidian')) return '📓';
  if (app.includes('spotify')) return '🎵';
  return '🪟';
}

const expandedApps = new Set();
const expandedAppContents = new Map();

function renderTopApps(apps) {
  const container = document.getElementById('appsList');
  if (!apps || apps.length === 0) {
    container.innerHTML = '<div class="empty-state">No app activity recorded yet today.</div>';
    return;
  }

  container.innerHTML = apps.map((app, idx) => {
    const colorClass = app.category === 'productive' ? 'var(--color-productive)' :
                       app.category === 'distracting' ? 'var(--color-distracting)' :
                       'var(--color-neutral)';
    const cleanId = `app-detail-${idx}`;
    const isExpanded = expandedApps.has(app.app_name);
    const cachedContent = expandedAppContents.get(app.app_name) || '';

    return `
      <div class="app-item-wrapper">
        <div class="app-item" onclick="toggleAppDetails('${escapeHtml(app.app_name)}', '${cleanId}', event)" title="Click arrow or row to expand/collapse">
          <div class="app-item-left">
            <span class="app-icon">${getAppIcon(app.app_name)}</span>
            <div class="app-info">
              <span class="app-name">${escapeHtml(app.app_name)}</span>
              <span class="badge badge-${app.category}">${app.category}</span>
            </div>
            <div class="app-bar-wrap">
              <div class="app-bar" style="width: ${app.percentage}%; background-color: ${colorClass};"></div>
            </div>
          </div>
          <div class="app-item-right">
            <span class="app-time">${formatSeconds(app.total_seconds)}</span>
            <span class="app-expand-btn" id="${cleanId}-icon" onclick="toggleAppDetails('${escapeHtml(app.app_name)}', '${cleanId}', event)">${isExpanded ? '▲' : '▼'}</span>
          </div>
        </div>
        <div class="app-subdetails" id="${cleanId}" style="display: ${isExpanded ? 'block' : 'none'};">
          ${isExpanded && cachedContent ? cachedContent : '<div class="subdetail-loading">Loading files / tabs...</div>'}
        </div>
      </div>
    `;
  }).join('');

  // If an item was previously expanded and content not yet cached, fetch it
  apps.forEach((app, idx) => {
    if (expandedApps.has(app.app_name) && !expandedAppContents.has(app.app_name)) {
      const cleanId = `app-detail-${idx}`;
      fetchSubdetails(app.app_name, cleanId);
    }
  });
}

async function toggleAppDetails(appName, containerId, event) {
  if (event) {
    event.stopPropagation();
  }

  const subContainer = document.getElementById(containerId);
  const icon = document.getElementById(`${containerId}-icon`);
  if (!subContainer) return;

  if (expandedApps.has(appName)) {
    // Collapse
    expandedApps.delete(appName);
    subContainer.style.display = 'none';
    if (icon) icon.textContent = '▼';
  } else {
    // Expand
    expandedApps.add(appName);
    subContainer.style.display = 'block';
    if (icon) icon.textContent = '▲';
    await fetchSubdetails(appName, containerId);
  }
}

async function fetchSubdetails(appName, containerId) {
  const subContainer = document.getElementById(containerId);
  if (!subContainer) return;

  try {
    const compParam = currentComputer ? `&computer=${encodeURIComponent(currentComputer)}` : '';
    const res = await fetch(`/api/app-details?app=${encodeURIComponent(appName)}&date=${currentDate}${compParam}`);
    if (!res.ok) throw new Error('Failed to fetch details');
    const items = await res.json();

    if (!items || items.length === 0) {
      const emptyHtml = '<div class="subdetail-empty">No separate files or tabs detected.</div>';
      subContainer.innerHTML = emptyHtml;
      expandedAppContents.set(appName, emptyHtml);
      return;
    }

    const html = items.map(item => {
      const icon = item.detail_type === 'file' ? '📁' : item.detail_type === 'tab' ? '📑' : '🪟';
      return `
        <div class="app-subdetail-item">
          <div class="subdetail-name">
            <span class="subdetail-icon">${icon}</span>
            <span class="subdetail-text" title="${escapeHtml(item.detail_name)}">${escapeHtml(item.detail_name)}</span>
            ${item.site_or_project ? `<span class="subdetail-tag">${escapeHtml(item.site_or_project)}</span>` : ''}
          </div>
          <div class="subdetail-right">
            <span class="badge badge-${item.category} badge-sm">${item.category}</span>
            <span class="subdetail-time">${formatSeconds(item.total_seconds)}</span>
          </div>
        </div>
      `;
    }).join('');

    subContainer.innerHTML = html;
    expandedAppContents.set(appName, html);
  } catch (err) {
    const errHtml = '<div class="subdetail-empty">Error loading details.</div>';
    subContainer.innerHTML = errHtml;
    expandedAppContents.set(appName, errHtml);
  }
}

function renderHourlyChart(hourly) {
  const container = document.getElementById('hourlyChart');
  container.innerHTML = '';

  const maxMinutesInHour = 60;

  hourly.forEach(h => {
    const col = document.createElement('div');
    col.className = 'hour-col';

    const prodHeight = (h.productive / maxMinutesInHour) * 100;
    const neutHeight = (h.neutral / maxMinutesInHour) * 100;
    const distHeight = (h.distracting / maxMinutesInHour) * 100;

    col.innerHTML = `
      <div class="hour-bar-segment segment-productive" style="height: ${prodHeight}%;" title="${h.hour}:00 - ${h.productive}m Productive"></div>
      <div class="hour-bar-segment segment-neutral" style="height: ${neutHeight}%;" title="${h.hour}:00 - ${h.neutral}m Neutral"></div>
      <div class="hour-bar-segment segment-distracting" style="height: ${distHeight}%;" title="${h.hour}:00 - ${h.distracting}m Distracting"></div>
      <span class="hour-label">${h.hour % 3 === 0 ? (h.hour === 0 ? '12a' : h.hour < 12 ? h.hour + 'a' : h.hour === 12 ? '12p' : (h.hour - 12) + 'p') : ''}</span>
    `;

    container.appendChild(col);
  });
}

async function loadTimeline() {
  try {
    const compParam = currentComputer ? `&computer=${encodeURIComponent(currentComputer)}` : '';
    const res = await fetch(`/api/timeline?date=${currentDate}${compParam}`);
    if (!res.ok) return;
    allSessions = await res.json();
    renderTimelineBar(allSessions);
    filterSessionsTable();
  } catch (err) {
    console.error('Error loading timeline:', err);
  }
}

function renderTimelineBar(sessions) {
  const container = document.getElementById('timelineBarContainer');
  container.innerHTML = '';

  if (!sessions || sessions.length === 0) {
    container.innerHTML = '<div style="color: var(--text-muted); padding: 6px 12px; font-size: 12px;">No sessions to display.</div>';
    return;
  }

  const daySeconds = 86400; // 24 * 3600

  sessions.forEach(sess => {
    try {
      const startDt = new Date(sess.start_time);
      const startSec = startDt.getHours() * 3600 + startDt.getMinutes() * 60 + startDt.getSeconds();
      const dur = Math.max(15, sess.duration_seconds); // At least 15s visual width
      const widthPct = (dur / daySeconds) * 100;
      const leftPct = (startSec / daySeconds) * 100;

      const seg = document.createElement('div');
      seg.className = `timeline-segment segment-${sess.category}`;
      seg.style.position = 'absolute';
      seg.style.left = `${leftPct}%`;
      seg.style.width = `${Math.max(0.2, widthPct)}%`;

      const startTimeStr = formatTimeOnly(sess.start_time);
      const endTimeStr = formatTimeOnly(sess.end_time);
      const detailLabel = sess.detail_name || sess.window_title;
      seg.title = `${startTimeStr} - ${endTimeStr} (${formatSeconds(sess.duration_seconds)})\n[${sess.computer_name || 'PC'}] ${sess.app_name}: ${detailLabel}`;

      container.appendChild(seg);
    } catch (e) {}
  });
}

function filterSessionsTable() {
  const query = document.getElementById('logSearchInput').value.toLowerCase().trim();
  const categoryFilter = document.getElementById('categoryFilter').value;

  const filtered = allSessions.filter(sess => {
    const matchCat = categoryFilter === 'all' || sess.category === categoryFilter;
    const matchQuery = !query ||
      (sess.app_name && sess.app_name.toLowerCase().includes(query)) ||
      (sess.detail_name && sess.detail_name.toLowerCase().includes(query)) ||
      (sess.computer_name && sess.computer_name.toLowerCase().includes(query)) ||
      (sess.window_title && sess.window_title.toLowerCase().includes(query));
    return matchCat && matchQuery;
  });

  renderSessionsTable(filtered);
}

function renderSessionsTable(sessions) {
  const tbody = document.getElementById('sessionTableBody');
  if (!sessions || sessions.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="table-empty">No matching activity records found.</td></tr>';
    return;
  }

  // Reverse chronological (newest first)
  const reversed = [...sessions].reverse();

  tbody.innerHTML = reversed.map(sess => {
    const startTimeStr = formatTimeOnly(sess.start_time);
    const endTimeStr = formatTimeOnly(sess.end_time);
    const durStr = formatSeconds(sess.duration_seconds);

    const icon = sess.detail_type === 'file' ? '📁' : sess.detail_type === 'tab' ? '📑' : sess.is_afk ? '☕' : '🪟';
    const detailTitle = sess.detail_name || sess.window_title;
    const compLabel = sess.computer_name || 'This PC';

    return `
      <tr>
        <td class="time-range">${startTimeStr} → ${endTimeStr}</td>
        <td class="duration-tag">${durStr}</td>
        <td><span class="device-pill" title="Recorded on: ${escapeHtml(compLabel)} (${escapeHtml(sess.user_name || '')})">💻 ${escapeHtml(compLabel)}</span></td>
        <td class="app-tag">${escapeHtml(sess.app_name)}</td>
        <td class="detail-cell">
          <div class="detail-line">
            <span class="detail-icon">${icon}</span>
            <span class="detail-title" title="${escapeHtml(detailTitle)}">${escapeHtml(detailTitle)}</span>
          </div>
          ${sess.site_or_project ? `<div class="detail-sub">${escapeHtml(sess.site_or_project)}</div>` : ''}
        </td>
        <td><span class="badge badge-${sess.category}">${sess.category}</span></td>
        <td>
          <button class="btn btn-secondary btn-sm" onclick="quickRule('${escapeHtml(sess.app_name)}')">
            Set Rule
          </button>
        </td>
      </tr>
    `;
  }).join('');
}

// RULES MODAL LOGIC
async function loadRules() {
  try {
    const res = await fetch('/api/rules');
    if (!res.ok) return;
    allRules = await res.json();
    renderRulesTable(allRules);
  } catch (err) {
    console.error('Error loading rules:', err);
  }
}

function renderRulesTable(rules) {
  const tbody = document.getElementById('rulesTableBody');
  if (!rules || rules.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="table-empty">No rules defined yet.</td></tr>';
    return;
  }

  tbody.innerHTML = rules.map(r => `
    <tr>
      <td>${r.rule_type === 'app' ? 'Application' : 'Window Title'}</td>
      <td><code>${escapeHtml(r.pattern)}</code></td>
      <td><span class="badge badge-${r.category}">${r.category}</span></td>
      <td>
        <button class="btn-icon-delete" onclick="deleteRule(${r.id})">✕</button>
      </td>
    </tr>
  `).join('');
}

async function handleAddRule(e) {
  e.preventDefault();
  const ruleType = document.getElementById('newRuleType').value;
  const pattern = document.getElementById('newRulePattern').value.trim();
  const category = document.getElementById('newRuleCategory').value;

  if (!pattern) return;

  try {
    const res = await fetch('/api/rules', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rule_type: ruleType, pattern, category })
    });
    if (res.ok) {
      document.getElementById('newRulePattern').value = '';
      await loadRules();
    }
  } catch (err) {
    console.error('Failed to add rule:', err);
  }
}

async function deleteRule(id) {
  try {
    const res = await fetch(`/api/rules/${id}`, { method: 'DELETE' });
    if (res.ok) {
      loadRules();
    }
  } catch (err) {
    console.error('Failed to delete rule:', err);
  }
}

async function handleReclassify() {
  const btn = document.getElementById('reclassifyBtn');
  btn.textContent = 'Reclassifying...';
  btn.disabled = true;
  try {
    await fetch('/api/reclassify', { method: 'POST' });
    await loadData();
    alert('All activities have been successfully reclassified against the current rules!');
  } catch (err) {
    alert('Failed to reclassify: ' + err);
  } finally {
    btn.textContent = 'Reclassify All Past Activities';
    btn.disabled = false;
  }
}

function quickRule(appName) {
  document.getElementById('rulesModal').classList.add('active');
  loadRules();
  document.getElementById('newRuleType').value = 'app';
  document.getElementById('newRulePattern').value = appName;
}

// HELPERS
function formatSeconds(sec) {
  const s = Math.round(sec || 0);
  const hours = Math.floor(s / 3600);
  const minutes = Math.floor((s % 3600) / 60);
  const seconds = s % 60;

  if (hours > 0) {
    return `${hours}h ${minutes.toString().padStart(2, '0')}m`;
  } else if (minutes > 0) {
    return `${minutes}m ${seconds.toString().padStart(2, '0')}s`;
  } else {
    return `${seconds}s`;
  }
}

function formatTimeOnly(isoStr) {
  if (!isoStr) return '--:--';
  try {
    const dt = new Date(isoStr);
    return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  } catch (e) {
    return isoStr.split('T')[1]?.substring(0, 8) || isoStr;
  }
}

function escapeHtml(str) {
  if (!str) return '';
  return str.replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
}
