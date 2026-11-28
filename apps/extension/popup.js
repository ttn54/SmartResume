document.getElementById("autofillBtn").addEventListener("click", async () => {
  const apiBase = document.getElementById("apiBase").value.replace(/\/$/, "");
  const token = document.getElementById("token").value.trim();
  const statusEl = document.getElementById("status");
  statusEl.textContent = "Fetching SmartResume profile & Answer Library...";

  try {
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const [profileRes, answersRes] = await Promise.all([
      fetch(`${apiBase}/api/v1/profile`, { headers, credentials: "include" }),
      fetch(`${apiBase}/api/v1/answers`, { headers, credentials: "include" }),
    ]);
    if (!profileRes.ok) throw new Error("Sign in or paste a valid SmartResume token.");
    const profile = await profileRes.json();
    const answers = answersRes.ok ? await answersRes.json() : [];

    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    chrome.tabs.sendMessage(tab.id, { type: "SMARTRESUME_AUTOFILL", profile, answers }, (resp) => {
      statusEl.textContent = resp?.filled
        ? `Autofilled ${resp.filled} form fields cleanly!`
        : "Ready — open an ATS application form to autofill.";
    });
  } catch (err) {
    statusEl.style.color = "#dc2626";
    statusEl.textContent = err.message;
  }
});
