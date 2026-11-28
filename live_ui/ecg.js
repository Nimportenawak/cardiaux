// ECG-style heartbeat animation driven by beats detected from the AirPods motion sensor.
// It is a display of beat timing, not an electrocardiogram. Data arrives via the
// 'live-data' event dispatched by live.js for each SSE message.
(function () {
  'use strict';
  var SPAN_S = 8;      // seconds visible
  var DELAY_S = 3.5;   // beats are confirmed a few seconds late; draw slightly in the past
  var $ = function (id) { return document.getElementById(id); };
  var cv = $('ecg'), ctx = cv.getContext('2d');
  var beats = [];      // {t, accel_mg, ibi_ms}
  var wave = null;     // {t0, fs, v[]}
  var offset = null;   // server_time - local time (s)
  var hr = null, garmin = null, lastPulseT = 0;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var STATUS = {
    ok: 'Measuring, signal good',
    ok_holding: 'Holding last value, signal briefly unclear',
    measuring: 'Collecting 10 s of signal...',
    hold_still: 'Hold your head still to read the heartbeat',
    low_quality: 'Signal unclear, hold still',
    no_data: 'Waiting for AirPods'
  };

  window.addEventListener('live-data', function (e) {
    var d = e.detail || {};
    if (typeof d.server_time === 'number') {
      var o = d.server_time - Date.now() / 1000;
      offset = offset === null ? o : offset * 0.9 + o * 0.1;
    }
    hr = d.airpods_hr || null;
    garmin = d.hr && typeof d.hr.bpm === 'number' ? d.hr.bpm : null;
    if (hr && Array.isArray(hr.beats)) {
      var last = beats.length ? beats[beats.length - 1].t : -1;
      hr.beats.forEach(function (b) {
        if (typeof b.t === 'number' && b.t > last + 0.05) { beats.push(b); last = b.t; }
      });
      if (beats.length > 60) beats.splice(0, beats.length - 60);
    }
    if (hr && hr.wave && Array.isArray(hr.wave.v)) wave = hr.wave;
    renderText();
  });

  function renderText() {
    var bpm = hr && typeof hr.bpm === 'number' ? hr.bpm : null;
    $('apBpm').textContent = bpm === null ? '--' : String(bpm);
    $('apStatus').textContent = STATUS[(hr && hr.status) || 'no_data'] || '';
    $('apDelta').textContent = (bpm !== null && garmin !== null)
      ? 'Garmin ' + garmin + ' bpm, difference ' + (bpm - garmin > 0 ? '+' : '') + (bpm - garmin) : '';
    var list = $('beatList');
    while (list.firstChild) list.removeChild(list.firstChild);
    beats.slice(-8).reverse().forEach(function (b, i) {
      var li = document.createElement('li');
      if (i === 0) li.className = 'new';
      var strong = document.createElement('b');
      strong.textContent = typeof b.ibi_ms === 'number' ? b.ibi_ms + ' ms' : 'first';
      li.appendChild(strong);
      li.appendChild(document.createTextNode(' / ' + (typeof b.accel_mg === 'number' ? b.accel_mg.toFixed(1) : '-') + ' mg'));
      list.appendChild(li);
    });
  }

  // Stylised PQRST complex, x in seconds after the beat (R peak at 0), returns -1..1
  function pqrst(x) {
    function g(c, w, a) { return a * Math.exp(-((x - c) * (x - c)) / (2 * w * w)); }
    return g(-0.16, 0.025, 0.12) + g(-0.025, 0.008, -0.12) + g(0, 0.011, 1.0) +
           g(0.03, 0.01, -0.25) + g(0.24, 0.045, 0.25);
  }

  function frame() {
    var w = cv.clientWidth, h = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    if (w && h) {
      if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
        cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      // grid
      ctx.strokeStyle = 'rgba(61,220,151,0.08)'; ctx.lineWidth = 1;
      for (var gx = 0; gx < w; gx += 24) { ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, h); ctx.stroke(); }
      for (var gy = 0; gy < h; gy += 24) { ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke(); }

      var nowS = Date.now() / 1000 + (offset || 0) - DELAY_S;
      var t0 = nowS - SPAN_S;
      var ecgH = h * 0.68, base = ecgH * 0.72, amp = ecgH * 0.6;
      // ECG-style trace
      ctx.beginPath();
      for (var px = 0; px <= w; px += 2) {
        var t = t0 + (px / w) * SPAN_S, y = 0;
        for (var i = beats.length - 1; i >= 0; i--) {
          var dx = t - beats[i].t;
          if (dx > 0.5) break;
          if (dx > -0.3) y += pqrst(dx);
        }
        var yy = base - y * amp;
        if (px === 0) ctx.moveTo(px, yy); else ctx.lineTo(px, yy);
      }
      ctx.strokeStyle = '#3ddc97'; ctx.lineWidth = 2.5; ctx.lineJoin = 'round';
      ctx.shadowColor = '#3ddc97'; ctx.shadowBlur = reduce ? 0 : 8; ctx.stroke(); ctx.shadowBlur = 0;

      // measured vibration envelope (bottom strip)
      var top = ecgH + 6, sh = h - top - 4;
      ctx.fillStyle = 'rgba(76,201,240,0.06)'; ctx.fillRect(0, top, w, sh);
      if (wave && sh > 10) {
        ctx.beginPath();
        var started = false;
        for (var k = 0; k < wave.v.length; k++) {
          var tk = wave.t0 + k / wave.fs;
          if (tk < t0 || tk > nowS) continue;
          var x = ((tk - t0) / SPAN_S) * w, yv = top + sh - wave.v[k] * sh;
          if (!started) { ctx.moveTo(x, yv); started = true; } else ctx.lineTo(x, yv);
        }
        ctx.strokeStyle = '#4cc9f0'; ctx.lineWidth = 1.5; ctx.stroke();
      }
      // beat markers
      ctx.fillStyle = '#ff5d6c';
      beats.forEach(function (b) {
        if (b.t < t0 || b.t > nowS) return;
        var bx = ((b.t - t0) / SPAN_S) * w;
        ctx.fillRect(bx - 1, top, 2, sh);
      });
      // pulse the heart icon as a beat crosses "now"
      for (var j = beats.length - 1; j >= 0; j--) {
        if (beats[j].t <= nowS) {
          if (beats[j].t > lastPulseT && nowS - beats[j].t < 0.3) {
            lastPulseT = beats[j].t;
            var heart = $('heart');
            heart.classList.add('beat');
            setTimeout(function () { heart.classList.remove('beat'); }, 140);
          }
          break;
        }
      }
    }
    window.requestAnimationFrame(frame);
  }
  window.requestAnimationFrame(frame);
})();
