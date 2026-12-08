(function () {
  const $ = (id) => document.getElementById(id);
  let activeProjectId = null;
  let configuredTools = [];

  async function api(path, options) {
    const response = await fetch(path, Object.assign({
      headers: { "Content-Type": "application/json" }
    }, options || {}));
    let payload = {};
    try { payload = await response.json(); } catch (_) { payload = {}; }
    if (!response.ok) {
      const detail = payload.detail;
      const message = detail && typeof detail === "object"
        ? (detail.message || detail.error || "Request failed")
        : (typeof detail === "string" ? detail : "Request failed");
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return payload;
  }

  function status(id, message, kind) {
    const node = $(id);
    node.textContent = message || "";
    node.className = "eda-status" + (kind ? " " + kind : "");
  }

  function addOption(select, value, label) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    select.appendChild(option);
  }

  async function loadTactoProducts() {
    const select = $("tacto-product");
    select.replaceChildren();
    try {
      const result = await api("/api/eda/products/tacto");
      const products = result.products || [];
      addOption(select, "", products.length ? "Choose a TACTO product…" : "No TACTO products yet");
      products.forEach((product) => {
        addOption(select, product.product_id,
          product.name + " · " + product.product_type + " · rev " + product.current_revision);
      });
    } catch (error) {
      addOption(select, "", "Could not load TACTO products");
      status("tacto-status", error.message, "error");
    }
  }

  function renderProjects(projects) {
    const list = $("project-list");
    list.replaceChildren();
    if (!projects.length) {
      const empty = document.createElement("p");
      empty.className = "eda-muted";
      empty.textContent = "No EDA projects onboarded yet.";
      list.appendChild(empty);
      $("project-detail").hidden = true;
      return;
    }
    projects.forEach((project) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "eda-project";
      button.dataset.projectId = project.project_id;
      const name = document.createElement("strong");
      name.textContent = project.name;
      const meta = document.createElement("small");
      meta.textContent = project.domain + " · " + project.source_id + " · " + project.source_revision;
      button.append(name, meta);
      button.addEventListener("click", () => {
        activeProjectId = project.project_id;
        loadProjectDetail(project.project_id, button);
        updateValidationButton();
      });
      list.appendChild(button);
    });
  }

  async function loadProjects() {
    const list = $("project-list");
    list.textContent = "Loading projects…";
    try {
      const result = await api("/api/eda/projects");
      renderProjects(result.projects || []);
    } catch (error) {
      list.textContent = "Could not load projects: " + error.message;
    }
  }

  async function loadProjectDetail(projectId, selectedButton) {
    document.querySelectorAll(".eda-project").forEach((node) => node.classList.remove("selected"));
    selectedButton.classList.add("selected");
    const panel = $("project-detail");
    const fields = $("project-fields");
    fields.replaceChildren();
    panel.hidden = false;
    const loading = document.createElement("dd");
    loading.textContent = "Loading…";
    fields.appendChild(loading);
    try {
      const project = await api("/api/eda/projects/" + encodeURIComponent(projectId));
      const manifest = project.manifest || {};
      const design = manifest.design_ref || {};
      const payload = manifest.payload_ref || {};
      const rows = [
        ["Project ID", project.project_id],
        ["Domain", project.domain],
        ["Source ID", project.source_id],
        ["Revision", project.source_revision],
        ["Design digest", design.content_digest || "Not declared"],
        ["Payload kind", payload.kind || "—"],
        ["Payload reference", payload.uri || "—"],
        ["Payload SHA-256", project.payload_sha256],
        ["Manifest schema", manifest.schema_version || "—"],
        ["Created", project.created_at]
      ];
      fields.replaceChildren();
      rows.forEach(([label, value]) => {
        const dt = document.createElement("dt");
        dt.textContent = label;
        const dd = document.createElement("dd");
        dd.textContent = String(value);
        fields.append(dt, dd);
      });
    } catch (error) {
      fields.replaceChildren();
      const dd = document.createElement("dd");
      dd.textContent = error.message;
      fields.appendChild(dd);
    }
  }

  $("onboard-tacto").addEventListener("click", async () => {
    const productId = $("tacto-product").value;
    if (!productId) {
      status("tacto-status", "Select a TACTO product first.", "error");
      return;
    }
    const button = $("onboard-tacto");
    button.disabled = true;
    status("tacto-status", "Creating the UEIF project snapshot…");
    try {
      const project = await api("/api/eda/projects/tacto", {
        method: "POST",
        body: JSON.stringify({ product_id: productId })
      });
      status("tacto-status", "Onboarded: " + project.name + " (" + project.project_id + ")", "success");
      await loadProjects();
    } catch (error) {
      status("tacto-status", error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  $("onboard-quenting").addEventListener("click", async () => {
    const designId = $("quenting-design-id").value.trim();
    const revision = $("quenting-revision").value.trim();
    const file = $("quenting-file").files[0];
    if (!designId || !revision || !file) {
      status("quenting-status", "Provide a design ID, revision and netlist JSON file.", "error");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      status("quenting-status", "Netlist JSON must be no larger than 2 MiB.", "error");
      return;
    }
    const button = $("onboard-quenting");
    button.disabled = true;
    status("quenting-status", "Reading and validating the Quenting netlist…");
    try {
      const netlist = JSON.parse(await file.text());
      const project = await api("/api/eda/projects/quenting", {
        method: "POST",
        body: JSON.stringify({
          design_id: designId,
          revision: revision,
          netlist: netlist
        })
      });
      status("quenting-status", "Imported: " + project.name + " (" + project.project_id + ")", "success");
      await loadProjects();
    } catch (error) {
      status("quenting-status", error instanceof SyntaxError
        ? "The selected file is not valid JSON."
        : error.message, "error");
    } finally {
      button.disabled = false;
    }
  });

  function updateValidationButton() {
    $("validate-eda-request").disabled = !activeProjectId || !$("eda-adapter").value || !$("eda-operation").value;
  }

  function populateSelect(select, values, emptyLabel) {
    select.replaceChildren();
    addOption(select, "", emptyLabel);
    values.forEach((value) => addOption(select, value, value));
  }

  function renderSelectedTool() {
    const selected = configuredTools.find((tool) => tool.adapter_id === $("eda-adapter").value);
    const operations = $("eda-operation");
    const formats = $("eda-output-format");
    if (!selected) {
      $("eda-adapter-capabilities").textContent = configuredTools.length
        ? "Select an adapter to inspect its declared capabilities."
        : "No adapters are configured. A trusted Studio host must explicitly register adapter instances; this page cannot install or import tools.";
      populateSelect(operations, [], "Select an adapter first");
      populateSelect(formats, [], "No output format selected");
      operations.disabled = true;
      formats.disabled = true;
      updateValidationButton();
      return;
    }
    $("eda-adapter-capabilities").textContent =
      selected.tool_name + " " + selected.tool_version +
      " · adapter " + selected.adapter_version +
      " · input: " + (selected.input_formats.join(", ") || "any declared by adapter") +
      " · output: " + (selected.output_formats.join(", ") || "not declared");
    populateSelect(operations, selected.operations, "Choose an operation…");
    populateSelect(formats, selected.output_formats, "No output format selected");
    operations.disabled = false;
    formats.disabled = false;
    updateValidationButton();
  }

  async function loadTools() {
    const select = $("eda-adapter");
    select.replaceChildren();
    try {
      const result = await api("/api/eda/tools");
      configuredTools = result.tools || [];
      addOption(select, "", configuredTools.length ? "Choose a configured adapter…" : "No adapters configured");
      configuredTools.forEach((tool) => {
        addOption(select, tool.adapter_id, tool.tool_name + " " + tool.tool_version + " · " + tool.adapter_id);
      });
      renderSelectedTool();
    } catch (error) {
      addOption(select, "", "Could not load adapters");
      $("eda-adapter-capabilities").textContent = error.message;
    }
  }

  $("eda-adapter").addEventListener("change", renderSelectedTool);
  $("eda-operation").addEventListener("change", updateValidationButton);
  function selectedRequestPayload() {
    let options;
    try {
      options = JSON.parse($("eda-options").value || "{}");
      if (!options || Array.isArray(options) || typeof options !== "object") {
        throw new Error("Request options must be a JSON object.");
      }
    } catch (error) {
      throw new Error(error.message || "Request options are not valid JSON.");
    }
    return {
      adapter_id: $("eda-adapter").value,
      operation: $("eda-operation").value,
      output_format: $("eda-output-format").value || null,
      options: options
    };
  }

  function updateValidationButton() {
    const enabled = Boolean(activeProjectId && $("eda-adapter").value && $("eda-operation").value);
    $("validate-eda-request").disabled = !enabled;
    $("submit-eda-job").disabled = !enabled;
  }

  $("validate-eda-request").addEventListener("click", async () => {
    if (!activeProjectId) {
      status("eda-validation-status", "Select a project before validating a request.", "error");
      return;
    }
    let payload;
    try { payload = selectedRequestPayload(); }
    catch (error) {
      status("eda-validation-status", error.message, "error");
      return;
    }
    const button = $("validate-eda-request");
    button.disabled = true;
    status("eda-validation-status", "Checking adapter capabilities and validating the request…");
    try {
      const result = await api("/api/eda/projects/" + encodeURIComponent(activeProjectId) + "/validate", {
        method: "POST", body: JSON.stringify(payload)
      });
      status("eda-validation-status", "Request validated. No provider job was submitted.", "success");
      appendRows($("eda-validation-fields"), [
        ["Project", result.project_id],
        ["Adapter", result.adapter_id],
        ["Operation", result.operation],
        ["Input format", result.input_format],
        ["Output format", result.output_format || "Not specified"],
        ["Request digest", result.request_digest],
        ["Submitted", String(result.submitted)]
      ]);
      $("eda-validation-result").hidden = false;
    } catch (error) {
      status("eda-validation-status", error.message, "error");
      $("eda-validation-result").hidden = true;
    } finally {
      updateValidationButton();
    }
  });

  $("submit-eda-job").addEventListener("click", async () => {
    if (!activeProjectId) return;
    let payload;
    try { payload = selectedRequestPayload(); }
    catch (error) {
      status("eda-validation-status", error.message, "error");
      return;
    }
    const button = $("submit-eda-job");
    button.disabled = true;
    status("eda-validation-status", "Submitting the explicitly selected EDA job…");
    try {
      const job = await api("/api/eda/projects/" + encodeURIComponent(activeProjectId) + "/jobs", {
        method: "POST", body: JSON.stringify(payload)
      });
      status("eda-validation-status", "Job created: " + job.job_id + " · " + job.state, "success");
      await loadJobs();
      await loadJobDetail(job.job_id);
    } catch (error) {
      status("eda-validation-status", error.message, "error");
    } finally {
      updateValidationButton();
    }
  });

  function appendRows(target, rows) {
    target.replaceChildren();
    rows.forEach(([label, value]) => {
      const dt = document.createElement("dt");
      dt.textContent = label;
      const dd = document.createElement("dd");
      dd.textContent = String(value === null || value === undefined ? "—" : value);
      target.append(dt, dd);
    });
  }

  async function loadJobDetail(jobId) {
    try {
      const [job, evidence] = await Promise.all([
        api("/api/eda/jobs/" + encodeURIComponent(jobId)),
        api("/api/eda/jobs/" + encodeURIComponent(jobId) + "/evidence")
      ]);
      $("eda-job-detail").hidden = false;
      appendRows($("eda-job-fields"), [
        ["Job ID", job.job_id],
        ["State", job.state],
        ["Operation", job.operation],
        ["Adapter", job.adapter_id],
        ["Provider job reference", job.provider_job_id_present ? "Stored securely by Studio host" : "Not assigned"],
        ["Request SHA-256", job.request_digest],
        ["Result SHA-256", job.result_digest || "Pending"],
        ["Created", job.created_at],
        ["Updated", job.updated_at],
        ["Error", job.error_message || "—"],
        ["Result summary", job.result ? job.result.summary : "Awaiting terminal result"]
      ]);
      const provenance = evidence.provenance;
      const verifications = provenance && provenance.verifications
        ? provenance.verifications.map((item) => item.artifact_id + ": " + item.status).join(" · ")
        : "Not available until the job reaches a terminal state";
      appendRows($("eda-evidence-fields"), [
        ["Provenance ID", provenance ? provenance.provenance_id : "Pending"],
        ["Project digest", provenance ? provenance.project_digest : "—"],
        ["Request digest", provenance ? provenance.request_digest : job.request_digest],
        ["Result digest", provenance ? provenance.result_digest : "—"],
        ["Tool", provenance ? provenance.tool_name + " " + provenance.tool_version : "—"],
        ["Artifacts", job.artifact_count || 0],
        ["Integrity checks", verifications],
        ["Evidence status", provenance ? "Recorded; see individual verification states" : "Pending"]
      ]);
      status("eda-job-status", "Loaded job " + job.job_id + ".", "success");
    } catch (error) {
      status("eda-job-status", error.message, "error");
    }
  }

  async function loadJobs() {
    const list = $("eda-job-list");
    list.textContent = "Loading jobs…";
    try {
      const result = await api("/api/eda/jobs");
      const jobs = result.jobs || [];
      list.replaceChildren();
      if (!jobs.length) {
        const empty = document.createElement("p");
        empty.className = "eda-muted";
        empty.textContent = "No EDA jobs submitted yet.";
        list.appendChild(empty);
        return;
      }
      jobs.forEach((job) => {
        const card = document.createElement("div");
        card.className = "eda-project";
        const title = document.createElement("strong");
        title.textContent = job.operation + " · " + job.state;
        const meta = document.createElement("small");
        meta.textContent = job.job_id + " · " + job.adapter_id + " · " + job.updated_at;
        const controls = document.createElement("div");
        controls.style.display = "flex";
        controls.style.gap = "8px";
        controls.style.flexWrap = "wrap";
        const detail = document.createElement("button");
        detail.type = "button";
        detail.className = "eda-button";
        detail.textContent = "VIEW EVIDENCE";
        detail.addEventListener("click", () => loadJobDetail(job.job_id));
        const refresh = document.createElement("button");
        refresh.type = "button";
        refresh.className = "eda-button";
        refresh.textContent = "REFRESH STATUS";
        refresh.addEventListener("click", async () => {
          try {
            await api("/api/eda/jobs/" + encodeURIComponent(job.job_id) + "/refresh", { method: "POST" });
            await loadJobs();
            await loadJobDetail(job.job_id);
          } catch (error) { status("eda-job-status", error.message, "error"); }
        });
        const cancel = document.createElement("button");
        cancel.type = "button";
        cancel.className = "eda-button";
        cancel.textContent = "REQUEST CANCELLATION";
        cancel.disabled = ["succeeded", "failed", "cancelled", "unknown", "cancel_requested"].includes(job.state);
        cancel.addEventListener("click", async () => {
          try {
            await api("/api/eda/jobs/" + encodeURIComponent(job.job_id) + "/cancel", { method: "POST" });
            await loadJobs();
            await loadJobDetail(job.job_id);
          } catch (error) { status("eda-job-status", error.message, "error"); }
        });
        controls.append(detail, refresh, cancel);
        card.append(title, meta, controls);
        list.appendChild(card);
      });
    } catch (error) {
      list.textContent = "Could not load EDA jobs: " + error.message;
    }
  }

  $("refresh-eda-jobs").addEventListener("click", loadJobs);

  $("refresh-projects").addEventListener("click", loadProjects);
  loadTactoProducts();
  loadProjects();
  loadTools();
  loadJobs();
}());
