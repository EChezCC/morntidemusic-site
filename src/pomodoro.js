// Timer is driven by a wall-clock end time so background tabs stay accurate.
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var mode = "50/10", phase = "focus", left = 3000, end = 0, ticker = 0, chimeOn = true, audio = null;
  var baseTitle = document.title;
  var today = function () { return new Date().toLocaleDateString("en-CA"); };
  var load = function (key) { try { return localStorage.getItem(key); } catch (e) { return null; } };
  var save = function (key, value) { try { localStorage.setItem(key, value); } catch (e) {} };

  function length() { return Number(mode.split("/")[phase === "focus" ? 0 : 1]) * 60; }
  function count() {
    var saved = (load("morntide.count") || "").split("|");
    return saved[0] === today() ? Number(saved[1]) : 0;
  }
  function render() {
    var text = String(Math.floor(left / 60)).padStart(2, "0") + ":" + String(left % 60).padStart(2, "0");
    var label = phase === "focus" ? "Focus" : "Break";
    $("digits").textContent = text;
    $("phase").textContent = label;
    $("progress").value = 1 - left / length();
    $("start").textContent = ticker ? "Pause" : "Start";
    $("count").textContent = count();
    document.title = ticker ? text + " · " + label + " | Morntide" : baseTitle;
  }
  function chime() {
    if (!chimeOn || !audio) return;
    [432, 648].forEach(function (hz, i) {
      var osc = audio.createOscillator(), gain = audio.createGain(), at = audio.currentTime + i * 0.35;
      osc.frequency.value = hz;
      gain.gain.setValueAtTime(0.0001, at);
      gain.gain.exponentialRampToValueAtTime(0.18, at + 0.4);
      gain.gain.exponentialRampToValueAtTime(0.0001, at + 2.4);
      osc.connect(gain).connect(audio.destination);
      osc.start(at);
      osc.stop(at + 2.5);
    });
  }
  function stop() { clearInterval(ticker); ticker = 0; }
  function run() {
    end = Date.now() + left * 1000;
    ticker = setInterval(tick, 250);
  }
  function go(next) { stop(); phase = next; left = length(); }
  function tick() {
    left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    if (left === 0) finish();
    render();
  }
  function finish() {
    chime();
    if (phase === "focus") {
      save("morntide.count", today() + "|" + (count() + 1));
      window.morntide.track("pomodoro_complete", { cta_location: mode });
      $("nudge-minutes").textContent = mode.split("/")[0];
      $("nudge").hidden = false;
      go("break");
      run();
    } else {
      go("focus");
    }
  }

  $("start").addEventListener("click", function () {
    if (ticker) {
      left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      stop();
    } else {
      var Ctx = window.AudioContext || window.webkitAudioContext;
      if (!audio && Ctx) audio = new Ctx();
      if (audio) audio.resume();
      if (phase === "focus") {
        $("nudge").hidden = true;
        if (left === length()) window.morntide.track("pomodoro_start", { cta_location: mode });
      }
      run();
    }
    render();
  });
  $("reset").addEventListener("click", function () { go(phase); render(); });
  $("skip").addEventListener("click", function () { go(phase === "focus" ? "break" : "focus"); render(); });
  $("chime").addEventListener("click", function () {
    chimeOn = !chimeOn;
    this.setAttribute("aria-pressed", chimeOn);
    this.textContent = "Chime: " + (chimeOn ? "On" : "Off");
  });
  document.querySelectorAll("[data-mode]").forEach(function (button) {
    button.addEventListener("click", function () {
      mode = button.dataset.mode;
      document.querySelectorAll("[data-mode]").forEach(function (b) { b.setAttribute("aria-pressed", b === button); });
      go("focus");
      render();
    });
  });
  $("task").value = load("morntide.task") || "";
  $("task").addEventListener("input", function () { save("morntide.task", this.value); });

  var wanted = new URLSearchParams(location.search).get("v");
  if (wanted && window.morntide.show($("soundscape"), wanted)) {
    document.querySelectorAll("[data-swap]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.swap === wanted); });
  }
  render();
})();
