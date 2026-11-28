chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type !== "SMARTRESUME_AUTOFILL") return;
  const { profile = {}, answers = [], preferences = {} } = msg;
  let filled = 0;

  const fullName = (profile.full_name || "").trim();
  const nameParts = fullName.split(/\s+/);
  const firstName = nameParts[0] || "";
  const lastName = nameParts.length > 1 ? nameParts.slice(1).join(" ") : "";

  const setVal = (el, val) => {
    if (!el || !val || el.disabled || el.readOnly) return;
    if (el.tagName === "SELECT") {
      const target = String(val).toLowerCase();
      const opt = Array.from(el.options).find(
        (o) => o.text.toLowerCase().includes(target) || o.value.toLowerCase().includes(target)
      );
      if (!opt) return;
      el.value = opt.value;
    } else {
      el.value = val;
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    filled += 1;
  };

  const labelTextFor = (el) => {
    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) return lbl.textContent || "";
    }
    const parentLabel = el.closest("label");
    return parentLabel ? parentLabel.textContent || "" : "";
  };

  const inputs = Array.from(document.querySelectorAll("input, textarea, select"));
  for (const el of inputs) {
    if (el.type === "hidden" || el.type === "file" || el.type === "submit") continue;
    const hint = `${el.name || ""} ${el.id || ""} ${el.placeholder || ""} ${el.getAttribute("aria-label") || ""} ${labelTextFor(el)}`.toLowerCase();

    if (hint.includes("linkedin")) setVal(el, profile.linkedin_url);
    else if (hint.includes("github")) setVal(el, profile.github_url);
    else if (hint.includes("portfolio") || hint.includes("website")) setVal(el, profile.portfolio_url);
    else if (hint.includes("email") || el.type === "email") setVal(el, profile.email);
    else if (hint.includes("phone") || el.type === "tel") setVal(el, profile.phone);
    else if (hint.includes("first") && hint.includes("name")) setVal(el, firstName);
    else if (hint.includes("last") && hint.includes("name")) setVal(el, lastName);
    else if (hint.includes("full") && hint.includes("name")) setVal(el, fullName);
    else if (hint.includes("location") || hint.includes("city")) setVal(el, profile.location);
    else if (hint.includes("sponsor") || hint.includes("authorization") || hint.includes("legally authorized")) {
      const auth = preferences.work_auth_matrix || {};
      const authorized = Object.values(auth).some((v) =>
        ["CITIZEN", "PR", "WORK_PERMIT", "STUDY_PERMIT"].includes(String(v).toUpperCase())
      );
      setVal(el, authorized ? "Yes" : "No");
    } else {
      for (const a of answers) {
        const key = (a.canonical_key || "").replace(/_/g, " ").toLowerCase();
        const qWords = (a.question_text || "")
          .toLowerCase()
          .split(/\W+/)
          .filter((w) => w.length >= 4);
        const keyHit = key && hint.includes(key);
        const overlap = qWords.filter((w) => hint.includes(w)).length;
        if (keyHit || (qWords.length >= 2 && overlap >= 2)) {
          setVal(el, a.answer_text);
          break;
        }
      }
    }
  }

  sendResponse({ filled });
});
