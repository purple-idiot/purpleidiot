(function () {
  const $ = (id) => document.getElementById(id);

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
      button.addEventListener("click", () => loadProjectDetail(project.project_id, button));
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

  $("refresh-projects").addEventListener("click", loadProjects);
  loadTactoProducts();
  loadProjects();
}());
