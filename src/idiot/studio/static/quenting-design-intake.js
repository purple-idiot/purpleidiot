(() => {
  "use strict";

  const $ = id => document.getElementById(id);
  const state = {
    projectId: "",
    cases: [],
    proposals: [],
    specifications: [],
    layouts: [],
    pdkManifests: [],
    gdsiiExports: [],
    klayoutReadbacks: [],
    drcRuns: [],
    preFoundryPackages: [],
    physicsAnalyses: [],
    physicsOptimizations: [],
    currentLayout: null,
    currentPdkManifestId: "",
    profiles: [],
    currentCase: null,
    currentProposal: null,
  };

  function node(tag, className, text) {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (text !== undefined) item.textContent = text;
    return item;
  }

  async function request(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: {
        ...(options.body ? {"Content-Type": "application/json"} : {}),
        ...(options.headers || {}),
      },
    });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(body.detail?.message || body.detail || "Request failed");
    }
    return body;
  }

  function setStatus(id, message, kind = "") {
    $(id).textContent = message;
    $(id).className = "status" + (kind ? " " + kind : "");
  }

  function projectUrl(suffix) {
    return "/api/quenting/projects/" + encodeURIComponent(state.projectId) + suffix;
  }

  async function loadProjects() {
    const result = await request("/api/quenting/projects");
    const select = $("project-select");
    select.replaceChildren(node("option", "", "Select an active project"));
    (result.projects || []).filter(project => project.status !== "archived").forEach(project => {
      const option = node("option", "", project.name + " · " + project.workspace_type);
      option.value = project.project_id;
      select.append(option);
    });
    if (result.active_project_id) select.value = result.active_project_id;
    state.projectId = select.value;
    setStatus("project-status", state.projectId
      ? "Active project loaded. Intake records are saved as immutable project revisions."
      : "Create and activate a Quenting project before starting engineering intake.");
    await loadProjectRecords();
  }

  async function loadProfiles() {
    const result = await request("/api/quenting/reference-design-profiles");
    state.profiles = result.profiles || [];
    const select = $("profile-select");
    select.replaceChildren(node("option", "", "Select a profile — no default"));
    state.profiles.forEach(profile => {
      const option = node("option", "", profile.name);
      option.value = profile.profile_id;
      select.append(option);
    });
    $("create-proposal").disabled = !state.projectId || !select.value;
  }

  async function loadProjectRecords() {
    if (!state.projectId) {
      state.cases = [];
      state.proposals = [];
      state.specifications = [];
      state.layouts = [];
      state.pdkManifests = [];
      state.gdsiiExports = [];
      state.klayoutReadbacks = [];
      state.drcRuns = [];
      state.preFoundryPackages = [];
      state.physicsAnalyses = [];
      state.physicsOptimizations = [];
      state.currentLayout = null;
      state.currentPdkManifestId = "";
      renderCases();
      renderProposals();
      renderChipSpecifications();
      renderPhysicalLayouts();
      renderPdkManifests();
      renderGdsiiExports();
      renderDrcRuns();
      renderPreFoundryPackages();
      renderPhysicsAnalyses();
      renderPhysicsOptimizations();
      return;
    }
    const [cases, proposals, specifications, layouts, pdkManifests, gdsiiExports, klayoutReadbacks, drcRuns, preFoundryPackages, physicsAnalyses, physicsOptimizations] = await Promise.all([
      request(projectUrl("/engineering-cases")),
      request(projectUrl("/engineering-proposals")),
      request(projectUrl("/chip-specifications")),
      request(projectUrl("/physical-layouts")),
      request(projectUrl("/pdk-manifests")),
      request(projectUrl("/gdsii-exports")),
      request(projectUrl("/klayout-readbacks")),
      request(projectUrl("/drc-runs")),
      request(projectUrl("/pre-foundry-packages")),
      request(projectUrl("/physics-analyses")),
      request(projectUrl("/physics-optimizations")),
    ]);
    state.cases = cases.cases || [];
    state.proposals = proposals.proposals || [];
    state.specifications = specifications.chip_specifications || [];
    state.layouts = layouts.physical_layouts || [];
    state.pdkManifests = pdkManifests.pdk_manifests || [];
    state.gdsiiExports = gdsiiExports.gdsii_exports || [];
    state.klayoutReadbacks = klayoutReadbacks.klayout_readbacks || [];
    state.drcRuns = drcRuns.drc_runs || [];
    state.preFoundryPackages = preFoundryPackages.pre_foundry_packages || [];
    state.physicsAnalyses = physicsAnalyses.physics_analyses || [];
    state.physicsOptimizations = physicsOptimizations.physics_optimizations || [];
    renderCases();
    renderProposals();
    renderChipSpecifications();
    renderPhysicalLayouts();
    renderPdkManifests();
    renderGdsiiExports();
    renderDrcRuns();
    renderPreFoundryPackages();
    renderPhysicsAnalyses();
    renderPhysicsOptimizations();
  }

  function renderCases() {
    const root = $("case-list");
    root.replaceChildren();
    if (!state.cases.length) {
      root.append(node("div", "empty", "No engineering cases saved in this project yet."));
      return;
    }
    state.cases.forEach(item => {
      const card = node("article", "item");
      const heading = node("h3", "", item.document.objective || "Untitled engineering case");
      const meta = node("p", "muted", "Revision " + item.revision + " · " + item.record_id);
      const open = node("button", "secondary", "Open case");
      open.type = "button";
      open.addEventListener("click", () => selectCase(item));
      card.append(heading, meta, open);
      root.append(card);
    });
  }

  function selectCase(item) {
    state.currentCase = item;
    state.currentProposal = null;
    $("discovery-panel").hidden = false;
    $("profile-panel").hidden = true;
    $("proposal-panel").hidden = true;
    $("objective").value = item.document.objective || "";
    $("continue-proposal").disabled = !item.document.objective;
    renderDiscovery();
    setStatus("case-status", "Opened case revision " + item.revision + ".");
  }

  function renderDiscovery() {
    const root = $("discovery-list");
    root.replaceChildren();
    const item = state.currentCase;
    if (!item) return;
    const answers = item.document.discovery_answers || [];
    const questions = item.discovery_questions || [];
    questions.forEach(question => {
      const previous = [...answers].reverse().find(answer => answer.question_id === question.id);
      const card = node("article", "item");
      const heading = node("h3", "", question.question);
      const purpose = node("p", "muted", question.purpose);
      const input = node("textarea");
      input.value = previous ? previous.answer : "";
      input.setAttribute("aria-label", question.question);
      const save = node("button", "secondary", "Save answer");
      save.type = "button";
      save.addEventListener("click", async () => {
        save.disabled = true;
        try {
          const updated = await request(
            projectUrl("/engineering-cases/" + encodeURIComponent(item.artifact_id) + "/answers"),
            {
              method: "POST",
              body: JSON.stringify({
                question_id: question.id,
                answer: input.value,
                actor: "user",
              }),
            }
          );
          state.currentCase = updated;
          await loadProjectRecords();
          renderDiscovery();
          $("continue-proposal").disabled = !updated.document.objective;
          setStatus("case-status", "Answer saved as case revision " + updated.revision + ".", "success");
        } catch (error) {
          setStatus("case-status", error.message, "error");
        } finally {
          save.disabled = false;
        }
      });
      card.append(heading, purpose, input, save);
      root.append(card);
    });
    if (!questions.length) root.append(node("div", "empty", "No discovery questions remain."));
  }

  async function renderProposals() {
    const root = $("proposal-list");
    $("proposal-history-panel").hidden = !state.proposals.length;
    root.replaceChildren();
    if (!state.proposals.length) {
      root.append(node("div", "empty", "No saved design proposals yet."));
      return;
    }
    state.proposals.forEach(item => {
      const card = node("article", "item");
      const heading = node("h3", "", item.document.design_name || item.document.profile_name);
      const meta = node("p", "muted", item.document.status + " · revision " + item.revision);
      const open = node("button", "secondary", "Open proposal");
      open.type = "button";
      open.addEventListener("click", () => selectProposal(item));
      card.append(heading, meta, open);
      root.append(card);
    });
  }

  function selectProposal(item) {
    state.currentProposal = item;
    $("proposal-panel").hidden = false;
    $("design-name").value = item.document.design_name || "";
    $("approve-synthetic-values").checked = false;
    $("generate-chip-spec").disabled = true;
    $("specification-output").hidden = true;
    renderProposal();
  }

  function renderProposal() {
    const item = state.currentProposal;
    if (!item) return;
    const document = item.document;
    $("design-name").value = document.design_name || "";
    setStatus(
      "proposal-status",
      "Proposal " + item.record_id + " · revision " + item.revision + " · " + document.status,
      document.status === "approved" ? "success" : document.status === "blocked" ? "error" : ""
    );
    const root = $("requirement-list");
    root.replaceChildren();
    (document.requirements || []).forEach(requirement => {
      const card = node("article", "item");
      const head = node("div", "item-head");
      head.append(
        node("h3", "", requirement.title),
        node("span", "pill " + requirement.decision, requirement.decision.toUpperCase())
      );
      card.append(head);
      card.append(node("p", "", requirement.description));
      card.append(node("p", "muted", "Why suggested: " + requirement.rationale));
      card.append(node("p", "muted", "Verification: " + requirement.verification_method));
      if (requirement.required) card.append(node("p", "muted", "Required for this reference profile."));
      const actions = node("div", "actions");
      const accept = node("button", "", requirement.decision === "accepted" ? "Accepted ✓" : "Yes — accept");
      accept.type = "button";
      const reject = node("button", "reject", requirement.decision === "rejected" ? "Rejected" : "No — reject");
      reject.type = "button";
      accept.disabled = requirement.decision === "accepted";
      reject.disabled = requirement.decision === "rejected";
      accept.addEventListener("click", () => decide(requirement.requirement_id, "accepted", accept));
      reject.addEventListener("click", () => decide(requirement.requirement_id, "rejected", reject));
      actions.append(accept, reject);
      card.append(actions);
      root.append(card);
    });

    const approved = item.approved_specification;
    $("approved-output").hidden = !approved;
    $("specification-generation").hidden = !approved;
    if (approved) {
      $("approved-digest").textContent =
        "Approved requirements digest: " + approved.specification_digest +
        "\nAccepted requirements: " + approved.accepted_requirements.length +
        "\nRejected optional requirements: " + approved.rejected_requirements.length +
        "\nNext stage: Q15.3 requirements-to-architecture and chip specification.";
    }
  }

  function renderChipSpecifications() {
    const panel = $("chip-specification-history-panel");
    const root = $("chip-specification-list");
    root.replaceChildren();
    panel.hidden = !state.specifications.length;
    state.specifications.forEach(item => {
      const card = node("article", "item");
      card.append(
        node("h3", "", item.document.name),
        node("p", "muted", "Revision " + item.document.revision + " · synthetic reference targets"),
        node("p", "muted", "Digest " + item.specification_digest)
      );
      const view = node("button", "secondary", "View specification");
      view.type = "button";
      view.addEventListener("click", () => {
        $("chip-specification-detail").hidden = false;
        $("chip-specification-detail").textContent = JSON.stringify({
          specification: item.document,
          specification_digest: item.specification_digest,
          parameter_source: item.parameter_source,
          source_artifact: item.parent_artifact_id,
        }, null, 2);
      });
      const existingLayout = state.layouts.find(layout => layout.parent_artifact_id === item.artifact_id);
      const layoutButton = node("button", "", existingLayout ? "Open layout preview" : "Compile structural layout");
      layoutButton.type = "button";
      layoutButton.addEventListener("click", () => {
        if (existingLayout) {
          showPhysicalLayout(existingLayout);
        } else {
          compilePhysicalLayout(item, layoutButton);
        }
      });
      const existingAnalysis = state.physicsAnalyses.find(analysis => analysis.parent_artifact_id === item.artifact_id);
      const physicsButton = node("button", "secondary", existingAnalysis ? "View ideal spectrum analysis" : "Run ideal transmon spectrum model");
      physicsButton.type = "button";
      physicsButton.addEventListener("click", () => {
        if (existingAnalysis) {
          showPhysicsAnalysis(existingAnalysis);
        } else {
          runPhysicsAnalysis(item, physicsButton);
        }
      });
      const existingOptimization = state.physicsOptimizations.find(optimization => optimization.parent_artifact_id === item.artifact_id);
      const optimizationButton = node("button", "secondary", existingOptimization ? "View EJ / EC fit" : "Optimize EJ / EC to match targets");
      optimizationButton.type = "button";
      optimizationButton.addEventListener("click", () => {
        if (existingOptimization) {
          showPhysicsOptimization(existingOptimization);
        } else {
          runPhysicsOptimization(item, optimizationButton);
        }
      });
      card.append(view, layoutButton, physicsButton, optimizationButton);
      root.append(card);
    });
  }

  function renderPhysicalLayouts() {
    const panel = $("physical-layout-history-panel");
    const root = $("physical-layout-list");
    root.replaceChildren();
    panel.hidden = !state.layouts.length;
    state.layouts.forEach(item => {
      const card = node("article", "item");
      card.append(
        node("h3", "", item.document.design_id),
        node("p", "muted", "Revision " + item.document.revision + " · structural validation only"),
        node("p", "muted", "Layout digest " + item.layout_digest)
      );
      const open = node("button", "secondary", "Open preview");
      open.type = "button";
      open.addEventListener("click", () => showPhysicalLayout(item));
      card.append(open);
      root.append(card);
    });
  }

  function showPhysicalLayout(item) {
    state.currentLayout = item;
    $("pdk-gdsii-panel").hidden = false;
    updateGdsiiButton();
    $("physical-layout-preview-panel").hidden = false;
    $("physical-layout-frame").srcdoc = item.svg;
    $("physical-layout-report").textContent = JSON.stringify({
      validation: item.validation_report,
      layout_digest: item.layout_digest,
      source_specification_digest: item.source_specification_digest,
      parent_artifact_id: item.parent_artifact_id,
      boundary: "Structural geometry validation only; no PDK DRC/LVS, clearance, impedance, EM, thermal or fabrication checks.",
    }, null, 2);
    $("physical-layout-preview-panel").scrollIntoView({behavior:"smooth",block:"start"});
  }

  function renderPhysicsOptimizations() {
    const panel = $("physics-optimization-history-panel");
    const root = $("physics-optimization-list");
    root.replaceChildren();
    panel.hidden = !state.physicsOptimizations.length;
    state.physicsOptimizations.forEach(item => {
      const card = node("article", "item");
      const results = item.document.results || [];
      const summary = results.map(result =>
        result.component_id + ": EJ " + result.optimized_EJ_GHz.toFixed(4) +
        " GHz / EC " + result.optimized_EC_GHz.toFixed(5) + " GHz"
      ).join(" · ");
      card.append(
        node("h3", "", item.document.design_name),
        node("p", "muted", "Fit status: " + item.optimization_status),
        node("p", "muted", summary)
      );
      const view = node("button", "secondary", "View optimization report");
      view.type = "button";
      view.addEventListener("click", () => showPhysicsOptimization(item));
      card.append(view);
      root.append(card);
    });
  }

  function showPhysicsOptimization(item) {
    $("physics-optimization-history-panel").hidden = false;
    $("physics-optimization-detail").hidden = false;
    $("physics-optimization-detail").textContent = JSON.stringify({
      optimization: item.document,
      optimization_digest: item.optimization_digest,
      parent_specification_artifact: item.parent_artifact_id,
    }, null, 2);
    $("physics-optimization-history-panel").scrollIntoView({behavior:"smooth",block:"start"});
  }

  async function runPhysicsOptimization(specification, button) {
    button.disabled = true;
    try {
      const result = await request(
        projectUrl("/chip-specifications/" + encodeURIComponent(specification.artifact_id) + "/ideal-transmon-optimization"),
        {method:"POST"}
      );
      await loadProjectRecords();
      showPhysicsOptimization(result);
      setStatus("specification-status", "Ideal EJ/EC fit saved. This is a circuit-model parameter fit, not physical layout or fabrication optimization.", "success");
    } catch (error) {
      setStatus("specification-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  function renderPhysicsAnalyses() {
    const panel = $("physics-analysis-history-panel");
    const root = $("physics-analysis-list");
    root.replaceChildren();
    panel.hidden = !state.physicsAnalyses.length;
    state.physicsAnalyses.forEach(item => {
      const card = node("article", "item");
      const results = item.document.results || [];
      const summary = results.map(result =>
        result.component_id + ": " + result.predicted_frequency_GHz.toFixed(4) +
        " GHz, alpha " + result.predicted_anharmonicity_MHz.toFixed(2) + " MHz"
      ).join(" · ");
      card.append(
        node("h3", "", item.document.design_name),
        node("p", "muted", "Solver: " + item.solver_status),
        node("p", "muted", summary)
      );
      const view = node("button", "secondary", "View model report");
      view.type = "button";
      view.addEventListener("click", () => showPhysicsAnalysis(item));
      card.append(view);
      root.append(card);
    });
  }

  function showPhysicsAnalysis(item) {
    $("physics-analysis-history-panel").hidden = false;
    $("physics-analysis-detail").hidden = false;
    $("physics-analysis-detail").textContent = JSON.stringify({
      analysis: item.document,
      analysis_digest: item.analysis_digest,
      parent_specification_artifact: item.parent_artifact_id,
    }, null, 2);
    $("physics-analysis-history-panel").scrollIntoView({behavior:"smooth",block:"start"});
  }

  async function runPhysicsAnalysis(specification, button) {
    button.disabled = true;
    try {
      const result = await request(
        projectUrl("/chip-specifications/" + encodeURIComponent(specification.artifact_id) + "/ideal-transmon-analysis"),
        {method:"POST"}
      );
      await loadProjectRecords();
      showPhysicsAnalysis(result);
      setStatus("specification-status", "Ideal single-transmon spectrum analysis saved. Target residuals are reported; no coupled-chip or EM simulation was run.", "success");
    } catch (error) {
      setStatus("specification-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  function renderPdkManifests() {
    const select = $("pdk-manifest-select");
    const previous = state.currentPdkManifestId;
    select.replaceChildren(node("option", "", "Select a PDK manifest — no default"));
    state.pdkManifests.forEach(item => {
      const option = node("option", "", item.document.pdk_id + " · " + item.document.revision);
      option.value = item.artifact_id;
      select.append(option);
    });
    if (state.pdkManifests.some(item => item.artifact_id === previous)) {
      select.value = previous;
    } else {
      state.currentPdkManifestId = "";
      select.value = "";
    }
    updateGdsiiButton();
  }

  function renderGdsiiExports() {
    const root = $("gdsii-export-list");
    root.replaceChildren();
    state.gdsiiExports.forEach(item => {
      const card = node("article", "item");
      card.append(
        node("h3", "", item.document.pdk_id + " · " + item.document.pdk_revision),
        node("p", "muted", item.byte_count + " bytes · " + item.document.byte_digest),
        node("p", "muted", "In-process read-back: " + (item.validation_report.passed ? "passed" : "failed")),
        node("p", "muted", "KLayout read-back: " + ((state.klayoutReadbacks.find(readback => readback.parent_artifact_id === item.artifact_id) || {}).readback_status || "not run"))
      );
      const actions = node("div", "actions");
      const download = node("button", "secondary", "Download GDSII");
      download.type = "button";
      download.addEventListener("click", () => downloadGdsii(item));
      const readback = node("button", "secondary", "KLayout read-back");
      readback.type = "button";
      readback.addEventListener("click", () => runKLayoutReadback(item, readback));
      const drc = node("button", "secondary", "Run configured DRC");
      drc.type = "button";
      drc.addEventListener("click", () => runConfiguredDrc(item, drc));
      const packageButton = node("button", "secondary", "Build pre-foundry handoff");
      packageButton.type = "button";
      packageButton.addEventListener("click", () => buildPreFoundryPackage(item, packageButton));
      actions.append(download, readback, drc, packageButton);
      card.append(actions);
      root.append(card);
    });
  }

  function renderPreFoundryPackages() {
    const root = $("pre-foundry-package-list");
    root.replaceChildren();
    state.preFoundryPackages.forEach(item => {
      const card = node("article", "item");
      card.append(
        node("h3", "", item.document.release_id),
        node("p", "muted", "Decision: " + item.release_decision),
        node("p", "muted", "Archive: " + item.package_bytes + " bytes · SHA-256 " + item.package_sha256),
        node("p", "muted", "Evidence gate: " + item.release_gate_report.decision),
        node("p", "muted", "Missing evidence categories: " + item.release_gate_report.missing_evidence_kinds.join(", "))
      );
      const download = node("button", "secondary", "Download engineering handoff ZIP");
      download.type = "button";
      download.addEventListener("click", () => downloadPreFoundryPackage(item, download));
      card.append(download);
      const detail = node("button", "secondary", "View blockers");
      detail.type = "button";
      detail.addEventListener("click", () => {
        $("gdsii-status").textContent = item.blockers.join("\\n");
      });
      card.append(detail);
      root.append(card);
    });
  }

  async function downloadPreFoundryPackage(item, button) {
    button.disabled = true;
    try {
      const packageArtifact = await request(
        projectUrl("/pre-foundry-packages/" + encodeURIComponent(item.artifact_id))
      );
      downloadBase64Artifact(
        {content_base64:packageArtifact.package_zip_base64},
        "quenting-pre-foundry-" + item.document.release_id + ".zip",
        "application/zip"
      );
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  async function buildPreFoundryPackage(item, button) {
    button.disabled = true;
    try {
      const result = await request(
        projectUrl("/gdsii-exports/" + encodeURIComponent(item.artifact_id) + "/pre-foundry-package"),
        {method:"POST"}
      );
      await loadProjectRecords();
      setStatus(
        "gdsii-status",
        "Reproducible engineering handoff built. Release decision: " + result.release_decision +
        ". Missing evidence and blockers are retained in the package manifest.",
        result.release_decision === "blocked" ? "error" : "success"
      );
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  function renderDrcRuns() {
    const root = $("drc-run-list");
    root.replaceChildren();
    state.drcRuns.forEach(item => {
      const card = node("article", "item");
      const document = item.document || {};
      const status = document.status || item.drc_status || "unknown";
      card.append(
        node("h3", "", "DRC execution: " + status),
        node("p", "muted", "Deck SHA-256: " + (document.provider_metadata?.drc_deck_sha256 || item.drc_deck_sha256 || "not recorded")),
        node("p", "muted", "Execution success is not proof of zero violations. Inspect the report.")
      );
      const report = (document.provider_metadata?.report_artifacts || item.report_artifacts || [])[0];
      if (report) {
        const download = node("button", "secondary", "Download DRC report");
        download.type = "button";
        download.addEventListener("click", () => downloadDrcReport(item, download));
        card.append(download);
      }
      const detail = node("button", "secondary", "View DRC evidence");
      detail.type = "button";
      detail.addEventListener("click", () => {
        $("gdsii-status").textContent = JSON.stringify(document, null, 2);
      });
      card.append(detail);
      root.append(card);
    });
  }

  async function downloadDrcReport(item, button) {
    button.disabled = true;
    try {
      const detail = await request(
        projectUrl("/drc-runs/" + encodeURIComponent(item.artifact_id))
      );
      const report = (detail.report_artifacts || [])[0];
      if (!report?.content_base64) {
        throw new Error("No retained DRC report bytes are available for this run.");
      }
      downloadBase64Artifact(report, "quenting-drc.lyrdb", "application/xml");
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  async function runConfiguredDrc(item, button) {
    button.disabled = true;
    try {
      const result = await request(
        projectUrl("/gdsii-exports/" + encodeURIComponent(item.artifact_id) + "/drc"),
        {method:"POST"}
      );
      if (result.status === "not_configured" || result.status === "blocked") {
        setStatus("gdsii-status", result.message, "error");
        return;
      }
      await loadProjectRecords();
      const executionStatus = result.drc_status || result.document?.status || "unknown";
      if (executionStatus === "failed") {
        setStatus("gdsii-status", "DRC process failed. Any retained report is available for inspection; no sign-off is inferred.", "error");
      } else {
        setStatus("gdsii-status", "DRC deck execution completed. Inspect its report for violations; execution completion is not a zero-violation result or sign-off.", "success");
      }
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  function downloadBase64Artifact(item, filename, mediaType) {
    const binary = atob(item.content_base64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
    const blob = new Blob([bytes], {type:mediaType});
    const url = URL.createObjectURL(blob);
    const link = node("a");
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  function updateGdsiiButton() {
    let validBindings = false;
    try {
      const bindings = JSON.parse($("layer-bindings-json").value || "null");
      validBindings = Array.isArray(bindings) && bindings.length > 0;
    } catch (_) {
      validBindings = false;
    }
    $("generate-gdsii").disabled =
      !state.currentLayout || !state.currentPdkManifestId || !validBindings;
  }

  $("create-synthetic-pdk").addEventListener("click", async () => {
    const button = $("create-synthetic-pdk");
    button.disabled = true;
    try {
      const created = await request(projectUrl("/pdk-manifests/synthetic-reference"), {
        method: "POST",
      });
      state.currentPdkManifestId = created.artifact_id;
      $("layer-bindings-json").value = JSON.stringify([
        {layer_role:"metal",layer_name:"metal",purpose:"metal"},
        {layer_role:"junction",layer_name:"junction",purpose:"junction"},
      ], null, 2);
      await loadProjectRecords();
      $("pdk-manifest-select").value = created.artifact_id;
      state.currentPdkManifestId = created.artifact_id;
      updateGdsiiButton();
      setStatus("gdsii-status", "Synthetic reference layer map saved. It is not a foundry PDK.", "success");
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  $("import-pdk-manifest").addEventListener("click", async () => {
    const button = $("import-pdk-manifest");
    button.disabled = true;
    try {
      const manifest = JSON.parse($("pdk-manifest-json").value);
      const created = await request(projectUrl("/pdk-manifests"), {
        method: "POST",
        body: JSON.stringify({manifest}),
      });
      $("layer-bindings-json").value = "";
      state.currentPdkManifestId = created.artifact_id;
      await loadProjectRecords();
      $("pdk-manifest-select").value = created.artifact_id;
      state.currentPdkManifestId = created.artifact_id;
      updateGdsiiButton();
      setStatus("gdsii-status", "PDK manifest imported and schema-validated. Source authenticity remains caller-declared.", "success");
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  $("pdk-manifest-select").addEventListener("change", event => {
    state.currentPdkManifestId = event.target.value;
    $("layer-bindings-json").value = "";
    updateGdsiiButton();
  });
  $("layer-bindings-json").addEventListener("input", updateGdsiiButton);

  $("generate-gdsii").addEventListener("click", async () => {
    if (!state.currentLayout || !state.currentPdkManifestId) return;
    const button = $("generate-gdsii");
    button.disabled = true;
    try {
      const layerBindings = JSON.parse($("layer-bindings-json").value);
      const created = await request(
        projectUrl("/physical-layouts/" + encodeURIComponent(state.currentLayout.artifact_id) + "/gdsii-exports"),
        {
          method: "POST",
          body: JSON.stringify({
            pdk_manifest_artifact_id: state.currentPdkManifestId,
            layer_bindings: layerBindings,
            cell_name: "QUENTING_CHIP",
          }),
        }
      );
      await loadProjectRecords();
      setStatus("gdsii-status", "GDSII export saved with in-process structural read-back. No foundry DRC/LVS was run.", "success");
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      updateGdsiiButton();
    }
  });

  function downloadGdsii(item) {
    const binary = atob(item.gdsii_base64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
    const blob = new Blob([bytes], {type:"application/octet-stream"});
    const url = URL.createObjectURL(blob);
    const link = node("a");
    link.href = url;
    link.download = (item.cell_name || "quenting-chip") + ".gds";
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async function runKLayoutReadback(item, button) {
    button.disabled = true;
    try {
      const result = await request(
        projectUrl("/gdsii-exports/" + encodeURIComponent(item.artifact_id) + "/klayout-readback"),
        {method:"POST"}
      );
      if (result.status === "not_available") {
        setStatus("gdsii-status", "KLayout is not installed on this Studio host: " + result.message, "error");
      } else {
        await loadProjectRecords();
        setStatus("gdsii-status", "KLayout external read-back " + result.status + ". This is not DRC/LVS.", result.status === "passed" ? "success" : "error");
      }
    } catch (error) {
      setStatus("gdsii-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  async function compilePhysicalLayout(specification, button) {
    button.disabled = true;
    try {
      const created = await request(
        projectUrl("/chip-specifications/" + encodeURIComponent(specification.artifact_id) + "/physical-layout"),
        {method: "POST"}
      );
      await loadProjectRecords();
      showPhysicalLayout(created);
      setStatus("specification-status", "Structural layout preview saved. Process-specific verification has not been run.", "success");
    } catch (error) {
      setStatus("specification-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  $("approve-synthetic-values").addEventListener("change", event => {
    $("generate-chip-spec").disabled = !event.target.checked;
  });

  $("generate-chip-spec").addEventListener("click", async () => {
    if (!state.currentProposal || !$("approve-synthetic-values").checked) return;
    const button = $("generate-chip-spec");
    button.disabled = true;
    try {
      const created = await request(
        projectUrl("/engineering-proposals/" + encodeURIComponent(state.currentProposal.artifact_id) + "/chip-specification"),
        {
          method: "POST",
          body: JSON.stringify({parameter_source: "synthetic_reference"}),
        }
      );
      $("specification-output").hidden = false;
      $("specification-output").textContent = JSON.stringify({
        specification: created.document,
        specification_digest: created.specification_digest,
        parameter_source: created.parameter_source,
        artifact_id: created.artifact_id,
      }, null, 2);
      await loadProjectRecords();
      setStatus("specification-status", "Synthetic reference chip specification saved as a project artifact. It is not process-qualified.", "success");
    } catch (error) {
      setStatus("specification-status", error.message, "error");
    } finally {
      button.disabled = !$("approve-synthetic-values").checked;
    }
  });

  async function decide(requirementId, decision, button) {
    const item = state.currentProposal;
    button.disabled = true;
    try {
      const updated = await request(
        projectUrl("/engineering-proposals/" + encodeURIComponent(item.artifact_id) + "/decisions"),
        {
          method: "POST",
          body: JSON.stringify({
            requirement_id: requirementId,
            decision,
            actor: "user",
          }),
        }
      );
      state.currentProposal = updated;
      await loadProjectRecords();
      renderProposal();
    } catch (error) {
      setStatus("proposal-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  $("project-select").addEventListener("change", async event => {
    state.projectId = event.target.value;
    state.currentCase = null;
    state.currentProposal = null;
    state.currentLayout = null;
    state.currentPdkManifestId = "";
    updateGdsiiButton();
    $("chip-specification-detail").hidden = true;
    $("chip-specification-detail").textContent = "";
    $("physical-layout-preview-panel").hidden = true;
    $("pdk-gdsii-panel").hidden = true;
    $("physics-analysis-history-panel").hidden = true;
    $("physics-optimization-history-panel").hidden = true;
    $("physics-optimization-detail").hidden = true;
    $("physics-optimization-detail").textContent = "";
    $("physics-analysis-detail").hidden = true;
    $("physics-analysis-detail").textContent = "";
    $("physical-layout-frame").srcdoc = "";
    $("discovery-panel").hidden = true;
    $("profile-panel").hidden = true;
    $("proposal-panel").hidden = true;
    try {
      await loadProjectRecords();
      setStatus("project-status", state.projectId ? "Project selected." : "Select an active project.");
    } catch (error) {
      setStatus("project-status", error.message, "error");
    }
  });

  $("create-case").addEventListener("click", async () => {
    if (!state.projectId) {
      setStatus("case-status", "Select an active project first.", "error");
      return;
    }
    const button = $("create-case");
    button.disabled = true;
    try {
      const created = await request(projectUrl("/engineering-cases"), {
        method: "POST",
        body: JSON.stringify({objective: $("objective").value}),
      });
      state.currentCase = created;
      $("discovery-panel").hidden = false;
      $("profile-panel").hidden = true;
      $("proposal-panel").hidden = true;
      await loadProjectRecords();
      renderDiscovery();
      $("continue-proposal").disabled = !created.document.objective;
      setStatus("case-status", "Engineering case created and saved.", "success");
    } catch (error) {
      setStatus("case-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  $("continue-proposal").addEventListener("click", () => {
    if (!state.currentCase || !state.currentCase.document.objective) {
      setStatus("case-status", "Capture an objective before creating a design proposal.", "error");
      return;
    }
    $("profile-panel").hidden = false;
    $("proposal-panel").hidden = true;
    $("profile-panel").scrollIntoView({behavior:"smooth",block:"start"});
  });

  $("profile-select").addEventListener("change", event => {
    $("create-proposal").disabled = !state.projectId || !event.target.value;
  });

  $("create-proposal").addEventListener("click", async () => {
    if (!state.currentCase || !$("profile-select").value) return;
    const button = $("create-proposal");
    button.disabled = true;
    try {
      const created = await request(
        projectUrl("/engineering-cases/" + encodeURIComponent(state.currentCase.artifact_id) + "/proposals"),
        {
          method: "POST",
          body: JSON.stringify({profile_id: $("profile-select").value}),
        }
      );
      state.currentProposal = created;
      $("proposal-panel").hidden = false;
      await loadProjectRecords();
      renderProposal();
      setStatus("profile-status", "Proposal created. Every requirement is pending until you decide.", "success");
    } catch (error) {
      setStatus("profile-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  $("save-name").addEventListener("click", async () => {
    if (!state.currentProposal) return;
    const button = $("save-name");
    button.disabled = true;
    try {
      const updated = await request(
        projectUrl("/engineering-proposals/" + encodeURIComponent(state.currentProposal.artifact_id) + "/name"),
        {
          method: "PATCH",
          body: JSON.stringify({name: $("design-name").value}),
        }
      );
      state.currentProposal = updated;
      await loadProjectRecords();
      renderProposal();
      setStatus("proposal-status", "Design name saved as proposal revision " + updated.revision + ".", "success");
    } catch (error) {
      setStatus("proposal-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  async function init() {
    try {
      await Promise.all([loadProfiles(), loadProjects()]);
      await loadProjectRecords();
    } catch (error) {
      setStatus("project-status", error.message, "error");
    }
  }

  init();
})();
