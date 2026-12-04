(function () {
  const pages = {
    home: document.getElementById("home-page"),
    creative: document.getElementById("creative-page"),
    placeholder: document.getElementById("placeholder-page")
  };
  const placeholderTitle = document.getElementById("placeholder-title");
  const labels = { storyboards: "Storyboards", generate: "Media Lab", gallery: "Asset Library", settings: "Settings" };

  function navigate(page) {
    Object.values(pages).forEach((node) => node.classList.add("hidden"));
    if (page === "home" || page === "creative") {
      pages[page].classList.remove("hidden");
    } else {
      placeholderTitle.innerHTML = (labels[page] || "Workspace") + " <em>coming next.</em>";
      pages.placeholder.classList.remove("hidden");
    }
    document.querySelectorAll(".rail-item").forEach((item) => {
      item.classList.toggle("active", item.dataset.page === page);
    });
  }

  document.querySelectorAll("[data-page]").forEach((item) => {
    item.addEventListener("click", () => navigate(item.dataset.page));
  });

  const prompt = document.getElementById("prompt");
  const counter = document.getElementById("char-count");
  function updateCount() { counter.textContent = prompt.value.length + " / 2000"; }
  prompt.addEventListener("input", updateCount);
  updateCount();

  document.getElementById("examples-button").addEventListener("click", () => {
    prompt.value = "A character defined by a strong silhouette, distinctive materials, a clear colour palette and a memorable emotional presence.";
    updateCount();
    prompt.focus();
  });

  document.querySelectorAll(".moods button").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".moods button").forEach((item) => item.classList.remove("chosen"));
      button.classList.add("chosen");
    });
  });

  document.getElementById("fit-button").addEventListener("click", () => {
    document.querySelector(".preview-placeholder").animate(
      [{ opacity: 0.55, transform: "scale(.98)" }, { opacity: 1, transform: "scale(1)" }],
      { duration: 240 }
    );
  });

  fetch("/health").then((response) => {
    if (!response.ok) throw new Error("health check failed");
    return response.json();
  }).then(() => {
    document.querySelector(".local-status").innerHTML = "<b></b> LOCAL WORKSPACE · ONLINE";
  }).catch(() => {
    document.querySelector(".local-status").textContent = "LOCAL PREVIEW";
  });
})(); 
