const form = document.querySelector("form");
const statusText = document.querySelector("#status");
const result = document.querySelector("#result");
const button = form.querySelector("button");
const types = { txt: "text/plain", html: "text/html", pdf: "application/pdf" };
const action = form.elements.namedItem("action");
const hospitalName = form.elements.namedItem("hospital_name");
const origin = form.elements.namedItem("origin");

action.addEventListener("change", () => {
  const replaces = action.value === "PUT";
  hospitalName.disabled = replaces;
  origin.disabled = replaces;
  document.querySelector("#hospital-name").hidden = replaces;
  document.querySelector("#allowed-origin").hidden = replaces;
  button.textContent = replaces ? "Replace and re-index" : "Index document";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  result.hidden = true;
  const fields = new FormData(form);
  const file = fields.get("document");
  const type = types[file.name.split(".").at(-1).toLowerCase()];
  if (!type || file.size > 256 * 1024) {
    statusText.textContent = "Choose a supported document up to 256 KiB.";
    return;
  }
  button.disabled = true;
  statusText.textContent = "Indexing document…";
  try {
    const parameters = new URLSearchParams();
    for (const name of ["hospital_name", "document_title", "origin"]) {
      if (fields.has(name)) parameters.set(name, fields.get(name));
    }
    const slug = encodeURIComponent(fields.get("slug"));
    const response = await fetch("/onboarding/" + slug + "?" + parameters, {
      method: action.value,
      headers: { "Content-Type": type },
      body: file,
    });
    const payload = await response.json();
    if (!response.ok) {
      statusText.textContent = typeof payload.detail === "string"
        ? payload.detail : "The document could not be indexed.";
      return;
    }
    statusText.textContent = "Document indexed. The widget is ready to preview.";
    document.querySelector("#preview").href = payload.preview_url;
    document.querySelector("#embed").textContent =
      '<iframe title="Visitor assistant" src="' + payload.widget_url +
      '" width="420" height="490"></iframe>';
    result.hidden = false;
  } catch {
    statusText.textContent = "The onboarding service is unavailable. Try again.";
  } finally {
    button.disabled = false;
  }
});
