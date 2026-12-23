/* PH-10.3.4.5 operator SLA monitoring dashboard. */
(() => {
  const opsToken = () => sessionStorage.getItem("picho.operator.token");
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const date = value => value ? new Date(value).toLocaleString() : "—";
  let bucket = "all";
  let approachingMinutes = 60;
  let selectedTicket = "";
  async function opsApi(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (opsToken()) headers.set("Authorization", "Bearer " + opsToken());
    const response = await fetch(path, {...options, headers});
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data?.detail || ("Request failed (" + response.status + ")"));
    return data;
  }
  function addSlaNav() {
    if (typeof adminNav !== "undefined" && !adminNav.some(x => x.page === "sla")) {
      if (!adminNav.some(x => x.section === "SUPPORT")) adminNav.push({section:"SUPPORT"});
      adminNav.push({page:"sla",icon:"◷",label:"SLA monitor"});
    }
  }
  const health = value => {
    const label = String(value || "not_scheduled").replaceAll("_", " ");
    const tone = value === "breached" ? "pending" : "";
    return '<span class="status ' + tone + '">' + esc(label) + '</span>';
  };
  async function renderSla() {
    document.getElementById("crumb").textContent = "SLA monitor";
    document.getElementById("page-title").textContent = "Support SLA monitor";
    document.getElementById("page-description").textContent =
      "Track response and resolution commitments, compliance and escalation history.";
    document.getElementById("eyebrow").textContent = "PLATFORM OPERATIONS";
    document.getElementById("navigation").innerHTML = navMarkup();
    document.getElementById("heading-actions").innerHTML =
      '<button class="btn" id="sla-refresh">Refresh</button>';
    const host = document.getElementById("page-content");
    host.innerHTML = '<div class="panel"><div class="panel-title">Loading SLA status…</div></div>';
    try {
      const params = "?approaching_minutes=" + approachingMinutes;
      const [summary, rows] = await Promise.all([
        opsApi("/api/v1/admin/support/sla/summary" + params),
        opsApi("/api/v1/admin/support/sla/tickets?bucket=" + encodeURIComponent(bucket) +
          "&limit=100&offset=0&approaching_minutes=" + approachingMinutes)
      ]);
      const metrics = [
        ["ACTIVE", summary.active], ["PAUSED", summary.paused], ["BREACHED", summary.breached],
        ["APPROACHING", summary.approaching], ["ON TRACK", summary.on_track],
        ["COMPLETED", summary.completed], ["BREACH EVENTS · 24H", summary.breach_events_24h]
      ];
      const cards = metrics.map(([label,value]) =>
        '<div class="panel"><div class="panel-sub">' + esc(label) +
        '</div><div style="font-size:28px;font-weight:700;margin-top:8px">' +
        esc(value) + '</div></div>').join("");
      const compliance = '<div class="grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-top:12px">' +
        '<div class="panel"><div class="panel-sub">FIRST RESPONSE COMPLIANCE</div><div style="font-size:26px;font-weight:700;margin-top:8px">' +
        esc(summary.response_compliance_percent) + '%</div><small>' + esc(summary.response_compliant) +
        ' of ' + esc(summary.response_samples) + ' measured</small></div>' +
        '<div class="panel"><div class="panel-sub">RESOLUTION COMPLIANCE</div><div style="font-size:26px;font-weight:700;margin-top:8px">' +
        esc(summary.resolution_compliance_percent) + '%</div><small>' + esc(summary.resolution_compliant) +
        ' of ' + esc(summary.resolution_samples) + ' measured</small></div></div>';
      const table = rows.length ? '<div class="table-wrap"><table><thead><tr>' +
        '<th>TICKET</th><th>WORKSPACE</th><th>PRIORITY</th><th>STATUS</th>' +
        '<th>FIRST RESPONSE</th><th>RESOLUTION</th><th>ASSIGNED TO</th><th></th></tr></thead><tbody>' +
        rows.map(row => '<tr><td><strong>' + esc(row.subject) + '</strong><br><small>' +
          esc(row.ticket_id) + '</small></td><td>' + esc(row.tenant_name) + '</td><td>' +
          esc(row.priority) + '</td><td>' + esc(row.ticket_status) + '</td><td>' +
          health(row.response_health) + '<br><small>' + esc(date(row.first_response_due_at)) +
          '</small></td><td>' + health(row.resolution_health) + '<br><small>' +
          esc(date(row.resolution_due_at)) + '</small></td><td>' +
          esc(row.assigned_to || "Unassigned") + '</td><td><button class="btn" data-sla-audit="' +
          esc(row.ticket_id) + '">History</button></td></tr>').join("") +
        '</tbody></table></div>' :
        '<div class="empty"><h3>No tickets in this SLA view</h3><p>Tickets with initialized SLA records will appear here.</p></div>';
      host.innerHTML = '<div class="grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px">' +
        cards + '</div>' + compliance +
        '<div class="panel" style="margin-top:16px"><div class="panel-head"><div><div class="panel-title">SLA ticket queue</div>' +
        '<div class="panel-sub">Approaching window: ' + approachingMinutes +
        ' minutes · SLA metadata only; conversation content is not shown</div></div>' +
        '<div style="display:flex;gap:8px;flex-wrap:wrap"><select id="sla-bucket" aria-label="Filter SLA tickets">' +
        ["all","breached","approaching","on_track","paused","completed"].map(x =>
          '<option value="' + x + '"' + (bucket === x ? ' selected' : '') + '>' +
          (x === "all" ? "All tickets" : x.replaceAll("_"," ")) + '</option>').join("") +
        '</select><select id="sla-window" aria-label="Approaching deadline window">' +
        [30,60,120,240,480].map(x => '<option value="' + x + '"' +
          (approachingMinutes === x ? ' selected' : '') + '>' + x + ' min window</option>').join("") +
        '</select></div></div>' + table +
        '<div id="sla-audit-panel"></div><p id="sla-feedback" role="status" style="padding:12px"></p></div>';
      if (selectedTicket) loadAudit(selectedTicket);
    } catch (error) {
      host.innerHTML = '<div class="notice api-error">' + esc(error.message) + '</div>';
    }
  }
  async function loadAudit(ticketId) {
    const panel = document.getElementById("sla-audit-panel");
    if (!panel) return;
    panel.innerHTML = '<div class="panel-sub" style="padding:14px">Loading escalation history…</div>';
    try {
      const events = await opsApi("/api/v1/admin/support/sla/tickets/" +
        encodeURIComponent(ticketId) + "/audit?limit=100");
      panel.innerHTML = '<div style="padding:16px;border-top:1px solid #e6ebf1"><div class="panel-title">SLA audit and escalation history</div>' +
        '<div class="panel-sub">Ticket ' + esc(ticketId) + '</div>' +
        (events.length ? '<div class="table-wrap"><table><thead><tr><th>EVENT</th><th>ACTOR</th><th>DETAILS</th><th>TIME</th></tr></thead><tbody>' +
          events.map(event => '<tr><td>' + esc(event.event_type.replaceAll("_"," ")) +
            '</td><td>' + esc(event.actor_role) + (event.actor_identifier ? '<br><small>' + esc(event.actor_identifier) + '</small>' : '') +
            '</td><td>' + esc(JSON.stringify(event.details || {})) + '</td><td>' +
            esc(date(event.occurred_at)) + '</td></tr>').join("") +
          '</tbody></table></div>' : '<p>No SLA audit events recorded.</p>') + '</div>';
    } catch (error) {
      panel.innerHTML = '<p class="notice api-error">' + esc(error.message) + '</p>';
    }
  }
  const priorRender = window.renderPage;
  window.renderPage = function() {
    priorRender();
    if (state.page === "sla" && state.mode === "admin") renderSla();
  };
  addSlaNav();
  document.addEventListener("change", event => {
    if (event.target.id === "sla-bucket") {
      bucket = event.target.value;
      selectedTicket = "";
      renderSla();
    } else if (event.target.id === "sla-window") {
      approachingMinutes = Number(event.target.value);
      selectedTicket = "";
      renderSla();
    }
  });
  document.addEventListener("click", event => {
    if (event.target.closest("#sla-refresh")) renderSla();
    const audit = event.target.closest("[data-sla-audit]");
    if (audit) {
      selectedTicket = audit.dataset.slaAudit;
      loadAudit(selectedTicket);
    }
  });
})();
