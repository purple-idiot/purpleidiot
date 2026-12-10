(() => {
  "use strict";
  const REPO = "purple-idiot/purpleidiot";
  const FEED = "https://raw.githubusercontent.com/purple-idiot/purpleidiot/codex-status/status/engineering-status.json";
  const ids = ["architecture-readiness","device-engineering","physical-cad","simulation-engineering","technology-verification","manufacturing-export","independent-acceptance"];
  const names = ["Architecture & Engineering Readiness","Device Engineering","Physical CAD","Simulation Engineering","Technology Verification","Manufacturing Export","Independent Acceptance"];
  const $ = id => document.getElementById(id);
  const esc = value => String(value ?? "—").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
  const date = value => { if (!value) return "No update reported"; const d = new Date(value); return Number.isNaN(+d) ? esc(value) : d.toLocaleString(); };
  const link = (url, label) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`;
  let localMode = ["127.0.0.1","localhost"].includes(location.hostname);
  let lastSnapshot = null;
  async function json(url) { const res = await fetch(url, {headers:{Accept:"application/json"}, cache:"no-store"}); if (!res.ok) throw new Error(`HTTP ${res.status}`); return res.json(); }
  async function githubJson(url) {
    const key=`quenting-portal-gh:${url}`;
    try { const saved=JSON.parse(localStorage.getItem(key)||"null"); if(saved&&Date.now()-saved.at<900000)return saved.data; } catch(_error) {}
    const data=await json(url);
    try { localStorage.setItem(key,JSON.stringify({at:Date.now(),data})); } catch(_error) {}
    return data;
  }
  function render(snapshot) {
    lastSnapshot = snapshot;
    const sync = snapshot.remote_sync || {};
    $("sync-label").textContent = localMode ? `Local bridge · remote sync ${sync.status || "unknown"}` : `codex-status feed · fetched ${new Date().toLocaleTimeString()}`;
    $("sync-dot").className = `dot ${sync.status === "online" || !localMode ? "online" : sync.status === "offline" ? "offline" : ""}`;
    $("updated").textContent = snapshot.updated_at ? `Snapshot updated ${date(snapshot.updated_at)}` : "No worker events reported";
    const streams = Array.isArray(snapshot.workstreams) ? snapshot.workstreams : [];
    const byId = Object.fromEntries(streams.map(s => [s.id,s]));
    const next = ids.find(id => (byId[id]?.status || "unknown") !== "completed");
    $("stage-title").textContent = next ? `Current engineering stage · ${names[ids.indexOf(next)]}` : "All listed engineering stages completed";
    $("roadmap").innerHTML = names.map((name,i)=>`<div class="stage ${ids[i]===next?"active":""}"><b>${i+1}</b><br>${esc(name)}</div>`).join("");
    $("workstream-count").textContent = `${streams.filter(s=>s.status === "running").length} running · ${streams.length} registered`;
    $("workstreams").innerHTML = streams.map(s => {
      const commit = s.latest_commit ? link(`https://github.com/${REPO}/commit/${encodeURIComponent(s.latest_commit)}`, s.latest_commit) : "—";
      const branch = s.branch ? link(`https://github.com/${REPO}/tree/${encodeURIComponent(s.branch)}`, s.branch) : "—";
      const pr = s.pull_request_url ? link(s.pull_request_url,"Pull request") : "—";
      return `<article class="card"><h3>${esc(s.id)}</h3><span class="status ${esc(s.status||"unknown")}">${esc(s.status||"unknown")}</span><dl class="fields"><dt>Worker</dt><dd>${esc(s.worker)}</dd><dt>Task</dt><dd>${esc(s.task)}</dd><dt>Branch</dt><dd>${branch}</dd><dt>Worktree</dt><dd>${esc(s.worktree)}</dd><dt>Heartbeat</dt><dd>${esc(date(s.heartbeat_at))}</dd><dt>Updated</dt><dd>${esc(date(s.updated_at))}</dd><dt>Commit</dt><dd>${commit}</dd><dt>Tests</dt><dd>${esc(s.test_status)}${s.test_command?` · ${esc(s.test_command)}`:""}</dd><dt>Changed files</dt><dd>${esc((s.changed_files||[]).join(", ")||"—")}</dd><dt>Pull request</dt><dd>${pr}</dd><dt>Blockers</dt><dd>${esc((s.blockers||[]).join("; ")||"None reported")}</dd></dl></article>`;
    }).join("") || `<p class="muted">No workstream snapshot available.</p>`;
    const events = [...(snapshot.events||[])].reverse();
    $("timeline").innerHTML = events.map(e=>{
      const commit=e.commit_sha?link(`https://github.com/${REPO}/commit/${encodeURIComponent(e.commit_sha)}`,"commit"):"";
      const pr=e.pull_request_url?link(e.pull_request_url,"pull request"):"";
      const branch=e.branch?link(`https://github.com/${REPO}/tree/${encodeURIComponent(e.branch)}`,"branch"):"";
      return `<li><b>${esc(e.event_type)}</b> · ${esc(e.workstream_id)} · ${esc(e.worker||"")}<div>${esc(e.summary||"")} ${commit} ${pr} ${branch}</div><time>${esc(date(e.timestamp))}</time></li>`;
    }).join("") || `<li class="muted">No activity events have been reported.</li>`;
    $("decisions").innerHTML = (snapshot.decisions||[]).slice().reverse().map(d=>`<div class="decision"><b>${esc(d.actor)}</b> · ${esc(date(d.timestamp))}<div>${esc(d.summary)}</div></div>`).join("") || `<p class="muted">No decisions recorded.</p>`;
  }
  async function loadStatus() {
    try { render(await json(localMode ? "/api/status" : FEED)); }
    catch(error) { $("sync-label").textContent = `Status feed unavailable · ${error.message}`; $("sync-dot").className="dot offline"; }
  }
  async function loadGithub() {
    const box=$("github");
    try {
      const endpoints=[`https://api.github.com/repos/${REPO}/branches?per_page=100`,`https://api.github.com/repos/${REPO}/pulls?state=all&per_page=30`,`https://api.github.com/repos/${REPO}/actions/runs?per_page=10`];
      const results=await Promise.allSettled(endpoints.map(githubJson));
      const [branchResult,pullResult,runResult]=results;
      const branches=branchResult.status==="fulfilled"?branchResult.value:[];
      const pulls=pullResult.status==="fulfilled"?pullResult.value:[];
      const runs=runResult.status==="fulfilled"?runResult.value:{workflow_runs:[]};
      const failures=results.filter(r=>r.status==="rejected").length;
      $("github-state").textContent=`Public GitHub API · ${failures?`${failures} source(s) unavailable`:`${branches.length} branches · ${pulls.length} recent PRs`}`;
      const recent=pulls.slice(0,8);
      const prDetails=await Promise.all(recent.map(async (p,index)=>{
        const state=p.merged_at?"merged":p.state==="closed"?"closed":p.draft?"proposed · draft":"open";
        if(index>=4) return `<p>${link(p.html_url,`#${p.number} ${p.title}`)} · ${state} · review detail not loaded</p>`;
        try {
          const [reviews,files]=await Promise.all([githubJson(p.url+"/reviews"),githubJson(p.url+"/files?per_page=12")]);
          const states=reviews.map(r=>r.state).filter(s=>["APPROVED","CHANGES_REQUESTED"].includes(s));
          const review=states.includes("CHANGES_REQUESTED")?"changes requested":states.includes("APPROVED")?"approved":states.length?"reviewed":"awaiting review";
          const filesText=files.map(f=>f.filename).join(", ")||"no file list";
          const state=p.merged_at?"merged":p.state==="closed"?"closed":p.draft?"proposed · draft":"open";
          return `<p>${link(p.html_url,`#${p.number} ${p.title}`)} · ${state} · ${review}<br><small>Changed files: ${esc(filesText)}</small></p>`;
        } catch(_error) { return `<p>${link(p.html_url,`#${p.number} ${p.title}`)} · ${p.merged_at?"merged":p.state==="closed"?"closed":p.draft?"proposed · draft":"open"} · review details unavailable</p>`; }
      }));
      const prs=recent.length?prDetails.join(""):`<p>No pull requests returned.</p>`;
      const recentRuns=runs.workflow_runs||[];
      const ci=recentRuns.slice(0,6).map(r=>`<p>${link(r.html_url,r.name||r.display_title)} · ${esc(r.status=== "completed"?r.conclusion:r.status)} · ${esc(r.head_branch||"")}</p>`).join("")||"<p>No Actions runs returned.</p>";
      const latest=recentRuns[0];
      box.innerHTML=`<article class="gh-card"><h3>Recent pull requests</h3>${pulls.length?prs:`<p>${pullResult.status==="rejected"?`Public pull request API unavailable · ${esc(pullResult.reason.message)}`:"No pull requests returned."}</p>`}</article><article class="gh-card"><h3>Latest GitHub Actions</h3>${latest?`<p>Latest: ${esc(latest.name)} · ${esc(latest.status==="completed"?latest.conclusion:latest.status)}</p>`:""}${runResult.status==="rejected"?`<p>Actions API unavailable · ${esc(runResult.reason.message)}</p>`:ci}</article><article class="gh-card"><h3>Branches (${branches.length})</h3><p>${branches.slice(0,14).map(b=>link(`https://github.com/${REPO}/tree/${encodeURIComponent(b.name)}`,b.name)).join(" · ")}</p><p>${branchResult.status==="rejected"?`Branch API unavailable · ${esc(branchResult.reason.message)}`:"Branch list is capped at the first 100 from the public API."}</p></article>`;
    } catch(error) { $("github-state").textContent=`GitHub metadata unavailable · ${error.message}`; box.innerHTML=`<p class="muted">Live GitHub API data could not be loaded. Retry later; no metadata is fabricated.</p>`; }
  }
  $("refresh").addEventListener("click",()=>{loadStatus();loadGithub();});
  $("show-demo").addEventListener("click",async()=>{try{const d=await json("/sample-status.demo.json");$("demo-result").textContent=`${d.notice} · ${d.events.length} synthetic event(s).`;}catch(e){$("demo-result").textContent=`Demo fixture unavailable: ${e.message}`;}});
  loadStatus(); loadGithub(); setInterval(loadStatus,60000); setInterval(loadGithub,120000);
})();
