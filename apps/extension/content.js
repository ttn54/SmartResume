chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type !== "SMARTRESUME_AUTOFILL") return;
  const { profile, answers } = msg;
  let filled = 0;

  const setVal = (el, val) => {
    if (!el || !val) return;
    el.value = val;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    filled += 1;
  };

  const inputs = Array.from(document.querySelectorAll("input, textarea"));
  for (const el of inputs) {
    const hint = `${el.name || ""} ${el.id || ""} ${el.placeholder || ""} ${el.getAttribute("aria-label") || ""}`.toLowerCase();
    if (hint.includes("linkedin")) setVal(el, profile.linkedin_url);
    else if (hint.includes("github")) setVal(el, profile.github_url);
    else if (hint.includes("phone")) setVal(el, profile.phone);
    else if (hint.includes("location") || hint.includes("city")) setVal(el, profile.location);
    else if (hint.includes("portfolio") || hint.includes("website")) setVal(el, profile.portfolio_url);
    else if (hint.includes("name") && !hint.includes("company")) setVal(el, profile.full_name);
    else {
      for (const a of answers || []) {
        if (a.canonical_key && hint.includes(a.canonical_key.replace("_", ""))) {
          setVal(el, a.answer_text);
          break;
        }
      }
    }
  }

  sendResponse({ filled });
});
