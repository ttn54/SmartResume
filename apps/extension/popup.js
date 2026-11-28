const apiBaseEl = document.getElementById("apiBase");
const tokenEl = document.getElementById("token");
const statusEl = document.getElementById("status");

if (typeof chrome !== "undefined" && chrome.storage?.local) {
  chrome.storage.local.get(["sr_api_base", "sr_ext_token"], (res) => {
    if (res.sr_api_base) apiBaseEl.value = res.sr_api_base;
    if (res.sr_ext_token) tokenEl.value = res.sr_ext_token;
  });
}

function saveConfig() {
  const apiBase = apiBaseEl.value.trim().replace(/\/$/, "") || "https://smartresume.dev";
  const token = tokenEl.value.trim();
  if (typeof chrome !== "undefined" && chrome.storage?.local) {
    chrome.storage.local.set({ sr_api_base: apiBase, sr_ext_token: token });
  }
  return { apiBase, token };
}

document.getElementById("autofillBtn").addEventListener("click", async () => {
  const { apiBase, token } = saveConfig();
  statusEl.style.color = "#475569";
  statusEl.textContent = "Fetching SmartResume profile & Answer Library...";

  try {
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const [profileRes, answersRes, prefsRes] = await Promise.all([
      fetch(`${apiBase}/api/v1/profile`, { headers, credentials: "include" }),
      fetch(`${apiBase}/api/v1/answers`, { headers, credentials: "include" }),
      fetch(`${apiBase}/api/v1/preferences`, { headers, credentials: "include" }),
    ]);
    if (!profileRes.ok) {
      throw new Error("Generate an Extension Token in Account Settings → Chrome Extension.");
    }
    const profile = await profileRes.json();
    const answers = answersRes.ok ? await answersRes.json() : [];
    const preferences = prefsRes.ok ? await prefsRes.json() : {};

    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    chrome.tabs.sendMessage(
      tab.id,
      { type: "SMARTRESUME_AUTOFILL", profile, answers, preferences },
      (resp) => {
        statusEl.style.color = "#059669";
        statusEl.textContent = resp?.filled
          ? `Autofilled ${resp.filled} form fields cleanly!`
          : "Connected — open an ATS application form to autofill.";
      }
    );
  } catch (err) {
    statusEl.style.color = "#dc2626";
    statusEl.textContent = err.message;
  }
});

document.getElementById("tailorBtn").addEventListener("click", async () => {
  const { apiBase } = saveConfig();
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const targetUrl = tab?.url || "";
  if (!targetUrl.startsWith("http")) {
    statusEl.style.color = "#dc2626";
    statusEl.textContent = "Open a job posting page first.";
    return;
  }
  const studioUrl = `${apiBase}/app/resumes?import_url=${encodeURIComponent(targetUrl)}`;
  chrome.tabs.create({ url: studioUrl });
});
