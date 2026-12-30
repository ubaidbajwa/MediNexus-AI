const form = document.querySelector("form");
const csrfToken = form.dataset.csrfToken;
const csrfHeaders = csrfToken ? { "X-CSRF-Token": csrfToken } : {};
const assignedHospital = form.dataset.assignedHospital;
if (assignedHospital) {
  const slug = form.elements.namedItem("slug");
  slug.value = assignedHospital;
  slug.readOnly = true;
  document.querySelector("#slug-hint").textContent =
    "This widget ID is assigned to your admin account.";
}
const fields = document.querySelector("#upload-fields");
const submitButton = form.querySelector('button[type="submit"]');
const action = form.elements.namedItem("action");
const hospitalPicker = form.elements.namedItem("existing_slug");
const filePicker = form.elements.namedItem("document");
const createFields = document.querySelector("#create-fields");
const replaceFields = document.querySelector("#replace-fields");
const listStatus = document.querySelector("#hospital-list-status");
const reloadButton = document.querySelector("#reload-hospitals");
const statusText = document.querySelector("#status");
const result = document.querySelector("#result");
const emptyWidget = document.querySelector("#widget-empty");
const embed = document.querySelector("#embed");
const copyStatus = document.querySelector("#copy-status");
const publishButton = document.querySelector("#publish-document");
const pendingPanel = document.querySelector("#pending-publication");
const publishedPanel = document.querySelector("#published-widget");
const fileTypes = new Map([
  ["txt", "text/plain"],
  ["html", "text/html"],
  ["pdf", "application/pdf"],
]);
const hospitals = new Map();
let busy = false;
let loadingHospitals = false;
let pendingHospitalLoad;
let selectedDocument;

const logoutButton = document.querySelector("#admin-logout");
logoutButton.hidden = !csrfToken;
logoutButton.addEventListener("click", async () => {
  logoutButton.disabled = true;
  try {
    const response = await fetch("/admin/logout", { method: "POST", headers: csrfHeaders });
    if (response.ok || response.status === 401) {
      location.replace("/admin/login");
      return;
    }
  } catch {
    // Keep the dashboard open when sign-out could not be confirmed.
  }
  showStatus("Could not sign out. Try again.", statusText, true);
  logoutButton.disabled = false;
});

function showStatus(message, target = statusText, error = false) {
  target.textContent = message;
  target.classList.toggle("error", error);
}

function showWidget(hospital) {
  selectedDocument = hospital;
  result.hidden = !hospital;
  emptyWidget.hidden = Boolean(hospital);
  showStatus("", copyStatus);
  if (!hospital) return;
  document.querySelector("#active-document").textContent = hospital.document_title;
  pendingPanel.hidden = hospital.published;
  publishedPanel.hidden = !hospital.published;
  document.querySelector("#pending-hash").textContent = hospital.document_sha256;
  document.querySelector("#active-origin").textContent = hospital.allowed_origin;
  document.querySelector("#preview").href = hospital.preview_url;
  embed.value = '<iframe title="Visitor assistant" src="' + hospital.widget_url
    + '" width="420" height="490"></iframe>';
}

publishButton.addEventListener("click", async () => {
  const hospital = selectedDocument;
  if (busy || !hospital || hospital.published) return;
  busy = true;
  updateForm();
  try {
    const response = await fetch("/onboarding/" + encodeURIComponent(hospital.slug) + "/publish", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", ...csrfHeaders },
      body: JSON.stringify(hospital.publication),
    });
    if (!response.ok) {
      showStatus("Publication failed. Refresh and review the current document.", statusText, true);
      return;
    }
    if (loadingHospitals) await pendingHospitalLoad;
    await refreshHospitals(hospital.slug);
    if (selectedDocument === hospital) showWidget(hospitals.get(hospital.slug));
    showStatus("Reviewed version published.");
  } catch {
    showStatus("Could not publish the document. Try again.", statusText, true);
  } finally {
    busy = false;
    updateForm();
  }
});

function updateForm() {
  const replacing = action.value === "PUT";
  createFields.hidden = replacing;
  createFields.disabled = replacing;
  replaceFields.hidden = !replacing;
  hospitalPicker.disabled = !replacing || loadingHospitals || !hospitals.size;
  submitButton.disabled = busy || (replacing && (loadingHospitals || !hospitalPicker.value));
  publishButton.disabled = busy;
  submitButton.textContent = busy ? "Indexing…" : replacing ? "Replace and re-index" : "Index document";
}

function explainFailure(status, payload) {
  if (status === 401) return "Sign in as a local admin to continue.";
  if (status === 503) return "Local admin login is unconfigured.";
  if (status === 413) return "The document is larger than 256 KiB.";
  if (status === 415) return "Choose a supported TXT, HTML, or PDF document.";
  if (typeof payload?.detail === "string") return payload.detail;
  if (status === 422) return "Check the form values and document contents, then try again.";
  if (status === 404) return "The hospital could not be found. Refresh the hospital list.";
  return "The onboarding request failed. Try again.";
}

function renderHospitals(preferredSlug) {
  hospitalPicker.replaceChildren(new Option("Choose a hospital", ""));
  for (const slug of [...hospitals.keys()].sort()) {
    const hospital = hospitals.get(slug);
    hospitalPicker.add(new Option(hospital.document_title + " (" + slug + ")", slug));
  }
  hospitalPicker.value = hospitals.has(preferredSlug) ? preferredSlug : "";
}

async function loadHospitals(preferredSlug = hospitalPicker.value) {
  if (loadingHospitals) return;
  loadingHospitals = true;
  reloadButton.hidden = true;
  showStatus("Loading indexed hospitals…", listStatus);
  updateForm();
  try {
    const response = await fetch("/onboarding", { credentials: "same-origin" });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      showStatus(explainFailure(response.status, payload), listStatus, true);
      reloadButton.hidden = false;
      return;
    }
    hospitals.clear();
    for (const hospital of payload.hospitals) {
      hospitals.set(hospital.slug, hospital);
    }
    renderHospitals(preferredSlug);
    showStatus(hospitals.size ? "" : "Add a hospital before replacing its document.", listStatus);
  } catch {
    showStatus("Could not load indexed hospitals. Try again.", listStatus, true);
    reloadButton.hidden = false;
  } finally {
    loadingHospitals = false;
    updateForm();
  }
}

action.addEventListener("change", () => {
  showStatus("");
  updateForm();
  showWidget(action.value === "PUT" ? hospitals.get(hospitalPicker.value) : null);
});
hospitalPicker.addEventListener("change", () => {
  showStatus("");
  updateForm();
  showWidget(hospitals.get(hospitalPicker.value));
});
reloadButton.addEventListener("click", async () => {
  await refreshHospitals();
  if (action.value === "PUT") showWidget(hospitals.get(hospitalPicker.value));
});

document.querySelector("#copy-embed").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(embed.value);
    showStatus("Embed code copied.", copyStatus);
  } catch {
    embed.focus();
    embed.select();
    showStatus("Clipboard unavailable. Copy the selected code manually.", copyStatus);
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  const values = new FormData(form);
  const file = filePicker.files[0];
  const type = fileTypes.get(file?.name.split(".").at(-1).toLowerCase());
  if (!file || !type || !file.size || file.size > 256 * 1024) {
    showStatus("Choose a nonempty TXT, HTML, or PDF up to 256 KiB.", statusText, true);
    return;
  }
  const creating = action.value === "POST";
  const slug = creating ? values.get("slug") : hospitalPicker.value;
  const title = values.get("document_title").trim();
  const name = creating ? values.get("hospital_name").trim() : "";
  if (!slug || !title || (creating && !name)) {
    showStatus("Enter a hospital and citation title.", statusText, true);
    return;
  }
  const parameters = new URLSearchParams({ document_title: title });
  if (creating) {
    parameters.set("hospital_name", name);
    parameters.set("origin", values.get("origin"));
  }

  busy = true;
  fields.disabled = true;
  fields.setAttribute("aria-busy", "true");
  updateForm();
  showStatus(creating ? "Indexing document…" : "Replacing and indexing document…");
  try {
    const response = await fetch("/onboarding/" + encodeURIComponent(slug) + "?" + parameters, {
      method: creating ? "POST" : "PUT",
      credentials: "same-origin",
      headers: { "Content-Type": type, ...csrfHeaders },
      body: file,
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      showStatus(explainFailure(response.status, payload), statusText, true);
      return;
    }
    const saved = { ...payload, slug, document_title: title };
    showWidget(saved);
    filePicker.value = "";
    showStatus("Document staged for review. Publish it to make it searchable.");
    if (loadingHospitals) await pendingHospitalLoad;
    hospitals.set(slug, saved);
    renderHospitals(slug);
    await refreshHospitals(slug);
  } catch {
    showStatus("The onboarding service is unavailable. Try again.", statusText, true);
  } finally {
    busy = false;
    fields.disabled = false;
    fields.removeAttribute("aria-busy");
    updateForm();
  }
});

function refreshHospitals(preferredSlug) {
  pendingHospitalLoad = loadHospitals(preferredSlug);
  return pendingHospitalLoad;
}

updateForm();
refreshHospitals();
