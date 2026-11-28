(function () {
  "use strict";
  var host = document.getElementById("signal-chart");
  if (!host) return;

  var N = 31, BASE_DAYS = 28, THRESH = 10, RUN = 3;
  var hr = [], sleep = [];
  for (var i = 0; i < N; i++) {
    if (i < BASE_DAYS) {
      hr.push(62 + Math.round(Math.sin(i * 1.7) * 2 + Math.cos(i * 0.9)));
      sleep.push(Math.round((7.5 + Math.sin(i * 1.3) * 0.3 + Math.cos(i * 2.1) * 0.2) * 10) / 10);
    } else {
      hr.push(78);
      sleep.push(5.2);
    }
  }
  var baseHr = hr.slice(0, BASE_DAYS).reduce(function (a, b) { return a + b; }, 0) / BASE_DAYS;
  var baseSl = sleep.slice(0, BASE_DAYS).reduce(function (a, b) { return a + b; }, 0) / BASE_DAYS;
  var flagDay = null, streak = 0;
  for (var d = 0; d < N; d++) {
    streak = hr[d] - baseHr >= THRESH ? streak + 1 : 0;
    if (streak >= RUN && flagDay === null) flagDay = d + 1;
  }

  var NS = "http://www.w3.org/2000/svg";
  function s(tag, attrs, text) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function h(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  var W = 640, H = 260, L = 44, R = 44, T = 16, B = 30;
  var pw = W - L - R, ph = H - T - B;
  function x(i) { return L + (pw * i) / (N - 1); }
  var hrMin = 55, hrMax = 85, slMin = 4, slMax = 9;
  function yHr(v) { return T + ph * (1 - (v - hrMin) / (hrMax - hrMin)); }
  function ySl(v) { return T + ph * (1 - (v - slMin) / (slMax - slMin)); }

  var wrap = h("div", "chart-wrap");
  wrap.appendChild(h("p", "chart-note",
    "Illustrative authored data, not clinical data."));
  var svg = s("svg", { viewBox: "0 0 " + W + " " + H, role: "img",
    "aria-label": "Resting heart rate and sleep hours over 31 days (illustrative)",
    width: "100%" });
  svg.appendChild(s("line", { x1: L, y1: T + ph, x2: W - R, y2: T + ph, stroke: "#999" }));
  svg.appendChild(s("line", { x1: L, y1: yHr(baseHr), x2: W - R, y2: yHr(baseHr),
    stroke: "#d9534f", "stroke-dasharray": "4 4", opacity: "0.6" }));
  svg.appendChild(s("text", { x: 4, y: T + 10, fill: "#d9534f", "font-size": "11" }, "bpm"));
  svg.appendChild(s("text", { x: W - R + 6, y: T + 10, fill: "#3b7ddd", "font-size": "11" }, "hours"));
  svg.appendChild(s("text", { x: L, y: H - 8, "font-size": "11", fill: "#666" }, "day 1"));
  svg.appendChild(s("text", { x: W - R, y: H - 8, "font-size": "11", fill: "#666",
    "text-anchor": "end" }, "day 31"));
  var hrLine = s("polyline", { fill: "none", stroke: "#d9534f", "stroke-width": "2" });
  var slLine = s("polyline", { fill: "none", stroke: "#3b7ddd", "stroke-width": "2" });
  var flagLine = s("line", { y1: T, y2: T + ph, stroke: "#222", "stroke-dasharray": "2 3",
    visibility: "hidden" });
  var flagText = s("text", { y: T + 12, "font-size": "11", fill: "#222" }, "flagged");
  flagText.setAttribute("visibility", "hidden");
  var cursor = s("line", { y1: T, y2: T + ph, stroke: "#555" });
  var dotHr = s("circle", { r: 4, fill: "#d9534f" });
  var dotSl = s("circle", { r: 4, fill: "#3b7ddd" });
  [hrLine, slLine, flagLine, flagText, cursor, dotHr, dotSl].forEach(function (e) { svg.appendChild(e); });
  wrap.appendChild(svg);

  var legend = h("p", "chart-note", "Red: resting heart rate (bpm). Blue: sleep (hours). Dashed: baseline heart rate.");
  wrap.appendChild(legend);

  var controls = h("div", "chart-controls");
  var play = h("button", "btn", "Play");
  play.type = "button";
  var range = document.createElement("input");
  range.type = "range"; range.min = "1"; range.max = String(N); range.value = "1";
  range.setAttribute("aria-label", "Day");
  var dayLabel = h("span", "chart-day", "Day 1");
  controls.appendChild(play); controls.appendChild(range); controls.appendChild(dayLabel);
  wrap.appendChild(controls);

  var readout = h("div", "chart-readout");
  readout.setAttribute("aria-live", "polite");
  wrap.appendChild(readout);
  host.appendChild(wrap);

  function pts(arr, yf, upto) {
    var p = [];
    for (var i = 0; i <= upto; i++) p.push(x(i).toFixed(1) + "," + yf(arr[i]).toFixed(1));
    return p.join(" ");
  }

  function update() {
    var day = parseInt(range.value, 10), i = day - 1;
    hrLine.setAttribute("points", pts(hr, yHr, i));
    slLine.setAttribute("points", pts(sleep, ySl, i));
    cursor.setAttribute("x1", x(i)); cursor.setAttribute("x2", x(i));
    dotHr.setAttribute("cx", x(i)); dotHr.setAttribute("cy", yHr(hr[i]));
    dotSl.setAttribute("cx", x(i)); dotSl.setAttribute("cy", ySl(sleep[i]));
    var flagged = flagDay !== null && day >= flagDay;
    flagLine.setAttribute("visibility", flagged ? "visible" : "hidden");
    flagText.setAttribute("visibility", flagged ? "visible" : "hidden");
    if (flagDay !== null) {
      flagLine.setAttribute("x1", x(flagDay - 1)); flagLine.setAttribute("x2", x(flagDay - 1));
      flagText.setAttribute("x", x(flagDay - 1) - 4);
      flagText.setAttribute("text-anchor", "end");
    }
    var lo = Math.max(0, i - 2), sum = 0;
    for (var j = lo; j <= i; j++) sum += hr[j];
    var mean = sum / (i - lo + 1);
    dayLabel.textContent = "Day " + day;
    readout.textContent = "";
    [
      "Baseline (days 1-28): " + baseHr.toFixed(1) + " bpm, " + baseSl.toFixed(1) + " h sleep",
      "Day " + day + ": " + hr[i] + " bpm, " + sleep[i] + " h sleep",
      "Rolling 3-day mean: " + mean.toFixed(1) + " bpm",
      flagged ? "Persistent deviation flagged on day " + flagDay +
        " (rule: " + RUN + " consecutive days at least " + THRESH + " bpm above baseline)"
        : "Not flagged yet (rule: " + RUN + " consecutive days at least " + THRESH + " bpm above baseline)"
    ].forEach(function (t) { readout.appendChild(h("div", "", t)); });
  }

  var timer = null;
  function stop() { if (timer) { clearInterval(timer); timer = null; } play.textContent = "Play"; }
  play.addEventListener("click", function () {
    if (timer) { stop(); return; }
    if (parseInt(range.value, 10) >= N) range.value = "1";
    play.textContent = "Pause";
    update();
    timer = setInterval(function () {
      var v = parseInt(range.value, 10);
      if (v >= N) { stop(); return; }
      range.value = String(v + 1);
      update();
      if (v + 1 >= N) stop();
    }, 250);
  });
  range.addEventListener("input", function () { stop(); update(); });
  update();
})();
