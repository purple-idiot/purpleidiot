(function () {
  const channel = ("BroadcastChannel" in window) ? new BroadcastChannel("purple-idiot-character-canvas") : null;
  const name = document.getElementById("canvas-name");
  const description = document.getElementById("canvas-description");
  const revision = document.getElementById("canvas-revision");
  function render(state) {
    if (!state) return;
    name.textContent = state.name || "Untitled character";
    description.textContent = state.description || "No character description yet.";
    revision.textContent = state.revision || "";
  }
  if (channel) {
    channel.addEventListener("message", (event) => {
      if (event.data && event.data.type === "canvas-state") render(event.data.state);
    });
    channel.postMessage({ type: "canvas-request-state" });
  } else {
    description.textContent = "This browser does not support live canvas synchronization. Reopen in a modern browser.";
  }
  document.getElementById("reattach-button").addEventListener("click", () => {
    if (channel) channel.postMessage({ type: "canvas-reattach" });
    window.close();
  });
  window.addEventListener("beforeunload", () => {
    if (channel) channel.postMessage({ type: "canvas-closed" });
  });
})();
