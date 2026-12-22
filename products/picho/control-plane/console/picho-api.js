/* Picho console API integration: operator authentication and deployment intents. */
(() => {
  const tokenKey = "picho.operator.token";
  const token = () => sessionStorage.getItem(tokenKey);
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  async function api(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (token()) headers.set("Authorization", "Bearer " + token());
    if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    const response = await fetch(path, {...options, headers});
    const data = response.status === 204 ? null : await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data?.detail || ("Request failed (" + response.status + ")"));
    return data;
  }
  function message(text, error = false) {
    const node = document.getElementById("picho-api-message");
    if (!node) return;
    node.textContent = text;
    node.className = error ? "notice api-error" : "notice";
    node.hidden = false;
  }
  function loginView() {
    document.getElementById("crumb").textContent = "Sign in";
    document.getElementById("page-title").textContent = "Picho Admin";
    document.getElementById("page-description").textContent = "Sign in with the configured operator account to access live control-plane data.";
    document.getElementById("eyebrow").textContent = "OPERATOR AUTHENTICATION";
    document.getElementById("navigation").innerHTML = "";
    document.getElementById("heading-actions").innerHTML = "";
    document.getElementById("page-content").innerHTML = `
      <div class="panel" style="max-width:520px"><div class="panel-head"><div><div class="panel-title">Operator sign in</div><div class="panel-sub">Uses the control-plane bootstrap credentials configured by the operator.</div></div></div>
      <form id="picho-login-form" class="form-row" style="display:grid;grid-template-columns:1fr;gap:14px;padding:22px">
        <div class="field"><label for="picho-email">Email</label><input id="picho-email" type="email" autocomplete="username" required></div>
        <div class="field"><label for="picho-password">Password</label><input id="picho-password" type="password" autocomplete="current-password" required></div>
        <button class="btn primary" type="submit">Sign in</button><p id="picho-login-error" role="alert"></p>
      </form></div>
      <div class="notice">Customer sign-in is not enabled yet. The current backend supports one operator identity only.</div>`;
  }
  async function loadDeployments() {
    const host = document.getElementById("picho-deployment-list");
    if (!host) return;
    host.innerHTML = '<p class="panel-sub">Loading deployments…</p>';
    try {
      const rows = await api("/api/v1/deployments?limit=100");
      if (!rows.length) {
        host.innerHTML = '<div class="empty"><div class="empty-icon">↗</div><h3>No deployment intents yet</h3><p>Create a deployment intent below. It will be recorded as queued; no customer code is built or published at this stage.</p></div>';
        return;
      }
      host.innerHTML = '<div class="table-wrap"><table><thead><tr><th>PROJECT</th><th>RUNTIME</th><th>PLAN</th><th>STATUS</th><th>CREATED</th><th>ID</th></tr></thead><tbody>' +
        rows.map(row => {
          const req = row.request || {};
          const created = row.created_at ? new Date(row.created_at).toLocaleString() : "—";
          return '<tr><td>' + esc(req.name || "—") + '</td><td>' + esc(req.runtime || "—") + '</td><td>' + esc(req.plan || "—") + '</td><td>' + esc(row.status || "—") + '</td><td>' + esc(created) + '</td><td title="' + esc(row.id) + '">' + esc(String(row.id || "").slice(0,8)) + '</td></tr>';
        }).join("") + '</tbody></table></div>';
    } catch (error) {
      host.innerHTML = '<p class="notice api-error">' + esc(error.message) + '</p>';
    }
  }
  function deploymentView() {
    const m = meta.deployments;
    document.getElementById("crumb").textContent = m[0];
    document.getElementById("page-title").textContent = m[0];
    document.getElementById("page-description").textContent = "Submit and inspect deployment intents recorded by the control plane.";
    document.getElementById("eyebrow").textContent = "PLATFORM OPERATIONS";
    document.getElementById("navigation").innerHTML = navMarkup();
    document.getElementById("heading-actions").innerHTML = '<button class="btn" id="picho-refresh-deployments" type="button">Refresh</button>';
    document.getElementById("page-content").innerHTML = `
      <div class="panel"><div class="panel-head"><div><div class="panel-title">New deployment intent</div><div class="panel-sub">Allowed runtimes: static, Python and Node. Public GitHub/GitLab HTTPS repository required.</div></div></div>
      <form id="picho-deployment-form" class="form-row" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;padding:22px">
        <div class="field"><label for="picho-project-name">Project name</label><input id="picho-project-name" pattern="[a-z0-9]+(?:-[a-z0-9]+)*" maxlength="48" placeholder="my-website" required></div>
        <div class="field" style="grid-column:span 2"><label for="picho-repository">Repository URL</label><input id="picho-repository" type="url" placeholder="https://github.com/org/repository" required></div>
        <div class="field"><label for="picho-branch">Branch</label><input id="picho-branch" value="main" required></div>
        <div class="field"><label for="picho-runtime">Runtime</label><select id="picho-runtime"><option value="static">Static</option><option value="python">Python</option><option value="node">Node</option></select></div>
        <div class="field"><label for="picho-plan">Plan</label><select id="picho-plan"><option value="shared">Shared</option><option value="dedicated">Dedicated</option></select></div>
        <button class="btn primary" type="submit">Record deployment intent</button><p id="picho-deployment-feedback" style="grid-column:1/-1" role="status"></p>
      </form></div>
      <div class="panel"><div class="panel-head"><div><div class="panel-title">Deployment history</div><div class="panel-sub">Live records returned by the authenticated deployment API.</div></div></div><div id="picho-deployment-list" style="padding:0 20px 20px"></div></div>
      <div class="notice"><b>Current product boundary:</b> a queued record confirms that the intent was saved. Build execution, artifact publishing, domains and rollback are not enabled yet.</div>`;
    loadDeployments();
  }
  const originalRenderPage = window.renderPage;
  window.renderPage = function() {
    if (!token()) return loginView();
    originalRenderPage();
    if (state.page === "deployments" && state.mode === "admin") deploymentView();
  };
  document.addEventListener("submit", async event => {
    if (event.target.id === "picho-login-form") {
      event.preventDefault();
      const errorNode = document.getElementById("picho-login-error");
      errorNode.textContent = "Signing in…";
      try {
        const result = await api("/api/v1/auth/token", {method:"POST", body:JSON.stringify({
          email:document.getElementById("picho-email").value,
          password:document.getElementById("picho-password").value
        })});
        sessionStorage.setItem(tokenKey, result.access_token);
        const identity = await api("/api/v1/auth/me");
        if (identity.role !== "operator") throw new Error("This console requires an operator account.");
        window.renderPage();
      } catch (error) {
        sessionStorage.removeItem(tokenKey);
        errorNode.textContent = error.message;
      }
    }
    if (event.target.id === "picho-deployment-form") {
      event.preventDefault();
      const feedback = document.getElementById("picho-deployment-feedback");
      feedback.textContent = "Recording deployment intent…";
      try {
        const key = (crypto.randomUUID ? crypto.randomUUID() : "picho-" + Date.now() + "-" + Math.random().toString(16).slice(2));
        const result = await api("/api/v1/deployments", {method:"POST", headers:{"Idempotency-Key":key}, body:JSON.stringify({
          name:document.getElementById("picho-project-name").value,
          repository_url:document.getElementById("picho-repository").value,
          branch:document.getElementById("picho-branch").value,
          runtime:document.getElementById("picho-runtime").value,
          plan:document.getElementById("picho-plan").value
        })});
        feedback.textContent = "Intent " + result.deployment_id + " recorded (" + result.status + "). Workload execution is not enabled.";
        event.target.reset();
        document.getElementById("picho-branch").value = "main";
        await loadDeployments();
      } catch (error) { feedback.textContent = error.message; }
    }
  });
  document.addEventListener("click", event => {
    if (event.target.closest("#picho-refresh-deployments")) loadDeployments();
    const mode = event.target.closest("[data-mode='customer']");
    if (mode) {
      event.preventDefault();
      event.stopImmediatePropagation();
      message("Customer accounts and customer authentication are not implemented yet. This session is operator-only.", true);
    }
    if (event.target.closest("[data-mode='admin']") && token()) {
      event.preventDefault();
      event.stopImmediatePropagation();
      state.mode = "admin"; state.page = "overview"; window.renderPage();
    }
  }, true);
  const originalSetMode = window.setMode;
  window.setMode = function(mode) {
    if (mode === "customer") { message("Customer accounts and customer authentication are not implemented yet.", true); return; }
    originalSetMode(mode);
  };
  if (token()) {
    api("/api/v1/auth/me").then(identity => {
      if (identity.role !== "operator") throw new Error("Not an operator");
      window.renderPage();
    }).catch(() => { sessionStorage.removeItem(tokenKey); loginView(); });
  } else loginView();
})();