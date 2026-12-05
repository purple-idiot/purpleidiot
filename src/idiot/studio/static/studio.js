(function () {
  const pages = {
    home: document.getElementById("home-page"),
    creative: document.getElementById("creative-page"),
    placeholder: document.getElementById("placeholder-page")
  };
  const placeholderTitle = document.getElementById("placeholder-title");
  const labels = { storyboards: "Storyboards", generate: "Media Lab", gallery: "Asset Library", settings: "Settings" };
  const $ = (id) => document.getElementById(id);
  const fields = ["description", "appearance", "personality", "background", "role", "behaviour"];
  let activeCharacterId = null;
  let pendingProposalId = null;
  let imageGenerationAvailable = false;
  let canvasWindow = null;
  const canvasChannel = ("BroadcastChannel" in window) ? new BroadcastChannel("purple-idiot-character-canvas") : null;
  let canvasView = { name: "Your character takes shape here.", description: "Create a character to activate the workspace.", revision: "v1" };

  function publishCanvasState() {
    if (canvasChannel) canvasChannel.postMessage({ type: "canvas-state", state: canvasView });
  }
  function setCanvasDetached(detached) {
    $("character-canvas").classList.toggle("canvas-is-detached", detached);
    $("canvas-detached-note").classList.toggle("hidden", !detached);
    $("detach-canvas-button").textContent = detached ? "CANVAS DETACHED" : "DETACH CANVAS ↗";
  }
  $("detach-canvas-button").addEventListener("click", () => {
    if (canvasWindow && !canvasWindow.closed) { canvasWindow.focus(); return; }
    canvasWindow = window.open("/canvas", "purple-idiot-character-canvas", "popup,width=1100,height=820");
    if (!canvasWindow) { status("The browser blocked the canvas window. Allow pop-ups for this local Studio.", true); return; }
    setCanvasDetached(true);
    publishCanvasState();
  });
  $("reattach-canvas-button").addEventListener("click", () => {
    if (canvasWindow && !canvasWindow.closed) canvasWindow.close();
    canvasWindow = null;
    setCanvasDetached(false);
  });
  if (canvasChannel) canvasChannel.addEventListener("message", (event) => {
    if (event.data && event.data.type === "canvas-request-state") publishCanvasState();
    if (event.data && event.data.type === "canvas-reattach") {
      canvasWindow = null;
      setCanvasDetached(false);
    }
    if (event.data && event.data.type === "canvas-closed") {
      canvasWindow = null;
      setCanvasDetached(false);
    }
  });

  const consoleEntries = [];
  const consolePanel = $("developer-console");
  function renderConsole() {
    const target = $("console-entries");
    target.replaceChildren();
    if (!consoleEntries.length) {
      const empty = document.createElement("p");
      empty.className = "console-empty";
      empty.textContent = "No runtime errors. Studio events will appear here.";
      target.appendChild(empty);
    }
    consoleEntries.slice().reverse().forEach((entry) => {
      const row = document.createElement("article");
      row.className = "console-entry";
      const heading = document.createElement("div");
      heading.className = "console-entry-heading";
      const identity = document.createElement("strong");
      identity.textContent = entry.name;
      const time = document.createElement("time");
      time.textContent = entry.time;
      heading.append(identity, time);
      const message = document.createElement("p");
      message.textContent = entry.message;
      const meta = document.createElement("small");
      meta.textContent = [entry.method && entry.path ? entry.method + " " + entry.path : entry.source, entry.status ? "HTTP " + entry.status : ""].filter(Boolean).join(" · ");
      row.append(heading, message, meta);
      target.appendChild(row);
    });
    $("console-count").textContent = String(consoleEntries.length);
    $("console-summary").textContent = consoleEntries.length + (consoleEntries.length === 1 ? " event" : " events");
  }
  function addConsoleError(error, context) {
    consoleEntries.push({
      name: error.name || "Error",
      message: error.message || String(error),
      time: new Date().toLocaleTimeString(),
      source: context || "Studio runtime",
      method: error.method || "",
      path: error.path || "",
      status: error.status || ""
    });
    if (consoleEntries.length > 100) consoleEntries.shift();
    renderConsole();
    consolePanel.classList.remove("hidden");
    consolePanel.setAttribute("aria-hidden", "false");
    $("developer-console-toggle").setAttribute("aria-expanded", "true");
  }
  $("developer-console-toggle").addEventListener("click", () => {
    const opening = consolePanel.classList.contains("hidden");
    consolePanel.classList.toggle("hidden", !opening);
    consolePanel.setAttribute("aria-hidden", String(!opening));
    $("developer-console-toggle").setAttribute("aria-expanded", String(opening));
  });
  $("console-close").addEventListener("click", () => {
    consolePanel.classList.add("hidden");
    consolePanel.setAttribute("aria-hidden", "true");
    $("developer-console-toggle").setAttribute("aria-expanded", "false");
  });
  $("console-clear").addEventListener("click", () => {
    consoleEntries.length = 0;
    renderConsole();
  });
  window.addEventListener("error", (event) => addConsoleError(event.error || new Error(event.message), "Browser runtime"));
  window.addEventListener("unhandledrejection", (event) => addConsoleError(event.reason instanceof Error ? event.reason : new Error(String(event.reason)), "Unhandled promise"));

  function navigate(page) {
    Object.values(pages).forEach((node) => node.classList.add("hidden"));
    if (page === "home" || page === "creative") pages[page].classList.remove("hidden");
    else {
      placeholderTitle.innerHTML = (labels[page] || "Workspace") + " <em>coming next.</em>";
      pages.placeholder.classList.remove("hidden");
    }
    document.querySelectorAll(".rail-item").forEach((item) => item.classList.toggle("active", item.dataset.page === page));
  }
  document.querySelectorAll("[data-page]").forEach((item) => item.addEventListener("click", () => navigate(item.dataset.page)));

  const prompt = $("prompt");
  const counter = $("char-count");
  function updateCount() { counter.textContent = prompt.value.length + " / 2000"; }
  prompt.addEventListener("input", updateCount);
  updateCount();
  $("examples-button").addEventListener("click", () => {
    prompt.value = "A character defined by a strong silhouette, distinctive materials, a clear colour palette and a memorable emotional presence.";
    updateCount();
    prompt.focus();
  });
  document.querySelectorAll(".moods button").forEach((button) => button.addEventListener("click", () => {
    document.querySelectorAll(".moods button").forEach((item) => item.classList.remove("chosen"));
    button.classList.add("chosen");
  }));
  $("fit-button").addEventListener("click", () => {
    document.querySelector(".preview-placeholder").animate(
      [{ opacity: 0.55, transform: "scale(.98)" }, { opacity: 1, transform: "scale(1)" }],
      { duration: 240 }
    );
  });

  function status(message, isError, error) {
    $("api-status").textContent = message;
    $("api-status").classList.toggle("error-text", Boolean(isError));
    if (error) addConsoleError(error, "Studio operation");
  }
  async function request(url, options) {
    const config = Object.assign({ headers: { "Content-Type": "application/json" } }, options || {});
    const method = (config.method || "GET").toUpperCase();
    let response;
    try {
      response = await fetch(url, config);
    } catch (cause) {
      const error = new Error(cause.message || "Unable to reach the local Studio service");
      error.name = cause.name || "NetworkError";
      error.method = method;
      error.path = url;
      throw error;
    }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = body.detail;
      const error = new Error(detail && typeof detail === "object" ? (detail.message || "No error message supplied") : (typeof detail === "string" ? detail : "Studio request failed"));
      error.name = detail && typeof detail === "object" ? (detail.error || "StudioError") : "StudioError";
      error.method = method;
      error.path = url;
      error.status = response.status;
      throw error;
    }
    return body;
  }
  function formPayload() {
    const data = { name: $("character-name").value.trim() };
    fields.forEach((field) => {
      data[field] = field === "appearance" ? prompt.value : $(field).value;
    });
    return data;
  }
  function renderSnapshot(snapshot) {
    activeCharacterId = snapshot.character_id;
    $("character-name").value = snapshot.character_name;
    fields.forEach((field) => {
      if (field === "appearance") prompt.value = snapshot.profile[field] || "";
      else $(field).value = snapshot.profile[field] || "";
    });
    updateCount();
    $("preview-name").textContent = snapshot.character_name;
    $("preview-description").textContent = snapshot.profile.description || snapshot.profile.appearance || "Character profile saved locally.";
    $("revision-label").textContent = "v" + snapshot.revision;
    canvasView = { name: snapshot.character_name, description: snapshot.profile.description || snapshot.profile.appearance || "Character profile saved locally.", revision: "v" + snapshot.revision };
    publishCanvasState();
    $("save-state").textContent = "SAVED LOCALLY";
    const selector = $("character-select");
    selector.value = snapshot.character_id;
    const versions = $("version-select");
    versions.innerHTML = '<option value="">Choose version</option>';
    snapshot.versions.forEach((version) => {
      const option = document.createElement("option");
      option.value = String(version);
      option.textContent = "Version " + version;
      versions.appendChild(option);
    });
    const proposals = snapshot.proposals.filter((item) => item.status === "pending");
    if (proposals.length) {
      pendingProposalId = proposals[proposals.length - 1].proposal_id;
      $("proposal-summary").textContent = "Pending profile proposal · " + proposals[proposals.length - 1].changed_fields.join(", ");
      $("proposal-review").classList.remove("hidden");
    } else {
      pendingProposalId = null;
      $("proposal-review").classList.add("hidden");
    }
    loadVisualProposals().catch((error) => status(error.message, true, error));
  }
  async function loadProject() {
    const project = await request("/api/project");
    $("project-title").textContent = project.title;
    const imageGeneration = project.image_generation || {};
    imageGenerationAvailable = Boolean(imageGeneration.available);
    const providers = Array.isArray(imageGeneration.providers) ? imageGeneration.providers : [];
    $("visual-provider-status").textContent = imageGenerationAvailable
      ? "PROVIDER READY · " + providers.join(", ")
      : "NO IMAGE PROVIDER";
    $("visual-provider-status").classList.toggle("available", imageGenerationAvailable);
    $("visual-provider-hint").textContent = imageGenerationAvailable
      ? "Generation is explicit and provider-backed. Candidates remain separate from the canonical profile until approved."
      : "No image provider is registered. Configure an image provider in the host application. The default local launcher does not bundle one.";
    $("generate-visual-button").disabled = !imageGenerationAvailable;
    const selector = $("character-select");
    selector.innerHTML = '<option value="">Select a character</option>';
    project.characters.forEach((character) => {
      const option = document.createElement("option");
      option.value = character.character_id;
      option.textContent = character.name;
      selector.appendChild(option);
    });
    if (project.characters.length) {
      const selected = project.active_character_id || project.characters[0].character_id;
      const snapshot = await request("/api/characters/" + encodeURIComponent(selected) + "/open", { method: "POST" });
      renderSnapshot(snapshot);
    }
  }

  function makeTextNode(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function renderVisualProposals(proposals) {
    const list = $("visual-proposal-list");
    list.replaceChildren();
    if (!proposals.length) {
      list.appendChild(makeTextNode("p", "visual-empty", "No visual proposals yet. Create a brief to generate character references."));
      return;
    }
    proposals.slice().reverse().forEach((proposal) => {
      const group = makeTextNode("section", "visual-proposal");
      const heading = makeTextNode("div", "visual-proposal-heading");
      heading.appendChild(makeTextNode("strong", "", "VISUAL PROPOSAL"));
      heading.appendChild(makeTextNode("span", "visual-state state-" + proposal.status, proposal.status.replaceAll("_", " ").toUpperCase()));
      group.appendChild(heading);
      const detail = makeTextNode("p", "visual-proposal-brief", proposal.brief || "Visual reference request");
      group.appendChild(detail);
      const provenance = [proposal.provider, proposal.model, "profile v" + proposal.base_revision].filter(Boolean).join(" · ");
      group.appendChild(makeTextNode("p", "visual-provenance", provenance));
      if (proposal.error) group.appendChild(makeTextNode("p", "visual-error", "Generation failed: " + proposal.error));
      const grid = makeTextNode("div", "visual-candidate-grid");
      (proposal.candidates || []).forEach((candidate) => {
        const card = makeTextNode("article", "visual-candidate");
        if (candidate.status === "staged" || candidate.status === "approved") {
          const image = document.createElement("img");
          image.src = "/api/visual-candidates/" + encodeURIComponent(candidate.candidate_id) + "/preview";
          image.alt = "Character visual candidate " + (candidate.ordinal + 1);
          image.loading = "lazy";
          image.addEventListener("error", () => { image.classList.add("preview-unavailable"); });
          card.appendChild(image);
        } else {
          card.appendChild(makeTextNode("div", "visual-candidate-unavailable", "Preview " + candidate.status));
        }
        card.appendChild(makeTextNode("strong", "candidate-state", candidate.status.toUpperCase()));
        card.appendChild(makeTextNode("small", "candidate-meta", candidate.width + " × " + candidate.height + " · " + candidate.mime_type + " · " + candidate.byte_size + " bytes"));
        if ((candidate.status === "staged" || candidate.status === "approved") && imageGenerationAvailable) {
          const variation = makeTextNode("button", "save-button secondary", "CREATE VARIATION");
          variation.type = "button";
          variation.addEventListener("click", async () => {
            const brief = $("visual-brief").value.trim();
            if (!brief) {
              status("Enter a variation brief in the Visual References panel first.", true);
              $("visual-brief").focus();
              return;
            }
            variation.disabled = true;
            try {
              await request("/api/characters/" + encodeURIComponent(activeCharacterId) + "/visual-proposals", {
                method: "POST",
                body: JSON.stringify({
                  brief,
                  count: Number($("visual-count").value),
                  source_candidate_id: candidate.candidate_id
                })
              });
              await loadVisualProposals();
              status("Image-conditioned variation generated from the selected source candidate.");
            } catch (error) {
              status(error.name + ": " + error.message, true, error);
              variation.disabled = false;
            }
          });
          card.appendChild(variation);
        }
        if (candidate.status === "staged" && (proposal.status === "ready" || proposal.status === "partially_decided")) {
          const actions = makeTextNode("div", "candidate-actions");
          const approve = makeTextNode("button", "save-button", "APPROVE");
          approve.type = "button";
          approve.addEventListener("click", async () => {
            approve.disabled = true;
            try {
              await request("/api/visual-proposals/" + encodeURIComponent(proposal.proposal_id) + "/candidates/" + encodeURIComponent(candidate.candidate_id) + "/approve", { method: "POST" });
              status("Visual reference approved and saved to the Creative asset library.");
              await loadVisualProposals();
            } catch (error) {
              status(error.name + ": " + error.message, true, error);
              approve.disabled = false;
            }
          });
          const reject = makeTextNode("button", "save-button secondary", "REJECT");
          reject.type = "button";
          reject.addEventListener("click", async () => {
            reject.disabled = true;
            try {
              await request("/api/visual-proposals/" + encodeURIComponent(proposal.proposal_id) + "/candidates/" + encodeURIComponent(candidate.candidate_id) + "/reject", { method: "POST" });
              status("Candidate rejected. Existing approved references are unchanged.");
              await loadVisualProposals();
            } catch (error) {
              status(error.name + ": " + error.message, true, error);
              reject.disabled = false;
            }
          });
          actions.append(approve, reject);
          card.appendChild(actions);
        } else if (candidate.status === "approved") {
          card.appendChild(makeTextNode("small", "approved-note", "Saved as a character reference"));
        }
        grid.appendChild(card);
      });
      if (!proposal.candidates || !proposal.candidates.length) {
        grid.appendChild(makeTextNode("p", "visual-empty", "No previewable candidates were produced."));
      }
      group.appendChild(grid);
      list.appendChild(group);
    });
  }

  async function loadVisualProposals() {
    if (!activeCharacterId) {
      renderVisualProposals([]);
      return;
    }
    const proposals = await request("/api/characters/" + encodeURIComponent(activeCharacterId) + "/visual-proposals");
    renderVisualProposals(proposals);
  }

  $("generate-visual-button").addEventListener("click", async () => {
    if (!activeCharacterId) { status("Create or select a character first.", true); return; }
    if (!imageGenerationAvailable) { status("No image provider is configured for this Studio host.", true); return; }
    const brief = $("visual-brief").value.trim();
    if (!brief) { status("Enter a visual generation brief first.", true); $("visual-brief").focus(); return; }
    const button = $("generate-visual-button");
    button.disabled = true;
    button.textContent = "GENERATING…";
    try {
      await request("/api/characters/" + encodeURIComponent(activeCharacterId) + "/visual-proposals", {
        method: "POST",
        body: JSON.stringify({ brief, count: Number($("visual-count").value) })
      });
      await loadVisualProposals();
      status("Visual candidates generated. Review each candidate and approve only the references you want to keep.");
    } catch (error) {
      status(error.name + ": " + error.message, true, error);
    } finally {
      button.disabled = !imageGenerationAvailable;
      button.textContent = "✧ GENERATE VISUALS";
    }
  });

  $("create-character-button").addEventListener("click", async () => {
    try {
      const snapshot = await request("/api/characters", { method: "POST", body: JSON.stringify(formPayload()) });
      await loadProject();
      renderSnapshot(snapshot);
      status("Character created, activated and saved to your local project.");
    } catch (error) { status(error.name + ": " + error.message, true, error); }
  });
  $("character-select").addEventListener("change", async (event) => {
    if (!event.target.value) return;
    try {
      const snapshot = await request("/api/characters/" + encodeURIComponent(event.target.value) + "/open", { method: "POST" });
      renderSnapshot(snapshot);
      status("Character profile loaded.");
    } catch (error) { status(error.message, true, error); }
  });
  $("propose-button").addEventListener("click", async () => {
    if (!activeCharacterId) { status("Create or select a character first.", true); return; }
    try {
      const changes = formPayload();
      delete changes.name;
      const result = await request("/api/characters/" + encodeURIComponent(activeCharacterId) + "/proposals", {
        method: "POST", body: JSON.stringify(changes)
      });
      pendingProposalId = result.proposal_id;
      const preview = await request("/api/proposals/" + encodeURIComponent(pendingProposalId) + "/preview");
      $("proposal-summary").textContent = "Preview ready for " + preview.name + " · " + result.changed_fields.join(", ");
      $("preview-name").textContent = preview.name + " · PROPOSAL PREVIEW";
      $("preview-description").textContent = preview.profile.description || preview.profile.appearance || "Proposed profile changes";
      $("revision-label").textContent = "PREVIEW";
      canvasView = { name: preview.name + " · PROPOSAL PREVIEW", description: preview.profile.description || preview.profile.appearance || "Proposed profile changes", revision: "PREVIEW" };
      publishCanvasState();
      $("proposal-review").classList.remove("hidden");
      status("Proposal created. Canonical profile is unchanged until accepted.");
    } catch (error) { status(error.message, true, error); }
  });
  $("accept-proposal").addEventListener("click", async () => {
    if (!pendingProposalId) return;
    try {
      const snapshot = await request("/api/proposals/" + encodeURIComponent(pendingProposalId) + "/accept", { method: "POST" });
      renderSnapshot(snapshot);
      status("Proposal accepted. New profile version saved.");
    } catch (error) { status(error.message, true, error); }
  });
  $("reject-proposal").addEventListener("click", async () => {
    if (!pendingProposalId) return;
    try {
      const snapshot = await request("/api/proposals/" + encodeURIComponent(pendingProposalId) + "/reject", { method: "POST" });
      renderSnapshot(snapshot);
      status("Proposal rejected. Canonical profile remains unchanged.");
    } catch (error) { status(error.message, true, error); }
  });
  $("restore-button").addEventListener("click", async () => {
    const version = Number($("version-select").value);
    if (!activeCharacterId || !version) { status("Choose a profile version to restore.", true); return; }
    try {
      const snapshot = await request("/api/characters/" + encodeURIComponent(activeCharacterId) + "/restore", {
        method: "POST", body: JSON.stringify({ version })
      });
      renderSnapshot(snapshot);
      status("Version restored as a new saved revision.");
    } catch (error) { status(error.message, true, error); }
  });

  fetch("/health").then((response) => {
    if (!response.ok) throw new Error("health check failed");
    return response.json();
  }).then(() => {
    document.querySelector(".local-status").innerHTML = "<b></b> LOCAL WORKSPACE · ONLINE";
    return loadProject();
  }).then(() => status("Local Creative project ready. Characters and profile history are saved on this computer."))
    .catch((error) => status(error.name + ": " + error.message, true, error));
})();