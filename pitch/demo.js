(function () {
  "use strict";
  var root = document.getElementById("demo-root");
  if (!root) return;

  var EVIDENCE = {
    schema_version: "1.0",
    context_id: "fixture-001",
    source_mode: "fixture",
    as_of: "2025-08-19T09:00:00",
    baseline: { resting_hr_bpm: 62, sleep_hours: 7.5, valid_days: 28 },
    recent: { resting_hr_bpm: 78, sleep_hours: 5.2, duration_days: 3 },
    event: { reason: "persistent_resting_hr_deviation", delta_bpm: 16 },
    limitations: ["Authored illustrative scenario, not clinical data."]
  };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  var panel = el("div", "demo-panel");
  var btn = el("button", "btn", "Generate insight");
  btn.type = "button";
  var out = el("div", "demo-output");
  out.setAttribute("aria-live", "polite");
  panel.appendChild(btn);
  panel.appendChild(out);
  root.appendChild(panel);

  function section(title, items) {
    var s = el("section", "demo-section");
    s.appendChild(el("h4", "", title));
    var ul = el("ul");
    (Array.isArray(items) ? items : []).forEach(function (t) {
      ul.appendChild(el("li", "", String(t)));
    });
    s.appendChild(ul);
    return s;
  }

  function showError() {
    out.textContent = "";
    out.appendChild(el("p", "demo-error",
      "We could not generate the insight right now. Please try again."));
    var retry = el("button", "btn", "Retry");
    retry.type = "button";
    retry.addEventListener("click", run);
    out.appendChild(retry);
  }

  function render(d) {
    out.textContent = "";
    var src = d.report_source === "claude" ? "claude" : "template";
    out.appendChild(el("span", "badge badge-" + src, "Source: " + src));
    out.appendChild(el("p", "demo-summary", String(d.summary || "")));
    out.appendChild(section("Observations", d.observations));
    out.appendChild(section("Possible explanations", d.possible_explanations));
    out.appendChild(section("Recommended next steps", d.recommended_next_steps));
    out.appendChild(section("Limitations", d.limitations));
    out.appendChild(el("p", "demo-urgency", "Urgency: " + String(d.urgency || "")));
  }

  function run() {
    btn.disabled = true;
    out.textContent = "Generating...";
    var ctrl = new AbortController();
    var timer = setTimeout(function () { ctrl.abort(); }, 20000);
    fetch("/insights/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(EVIDENCE),
      signal: ctrl.signal
    })
      .then(function (r) {
        if (r.status !== 200) throw new Error("status " + r.status);
        return r.json();
      })
      .then(render)
      .catch(showError)
      .then(function () {
        clearTimeout(timer);
        btn.disabled = false;
      });
  }

  btn.addEventListener("click", run);
})();
