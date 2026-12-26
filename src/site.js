// Shared behaviour: GA4 click events, click-to-play facades, session switchers, filters, Guides menu, live status.
(function () {
  function track(name, params) {
    if (typeof gtag === "function") gtag("event", name, Object.assign({ page_group: document.body.dataset.group || "site", transport_type: "beacon" }, params));
  }

  // Put another video's poster into a container and point the watch link at it.
  function show(box, id) {
    var tpl = document.getElementById("swap-" + id);
    if (!tpl) return false;
    box.replaceChildren(tpl.content.cloneNode(true));
    var watch = box.parentNode.querySelector("[data-watch]");
    if (watch) {
      watch.href = watch.href.replace(/v=[^&]+/, "v=" + id);
      watch.dataset.vid = id;
    }
    return true;
  }

  function play(button) {
    var frame = document.createElement("iframe");
    frame.src = "https://www.youtube-nocookie.com/embed/" + button.dataset.vid + "?autoplay=1&rel=0&playsinline=1";
    frame.title = button.dataset.title;
    frame.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    frame.allowFullscreen = true;
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    button.parentNode.replaceChildren(frame);
    frame.focus();
  }

  window.morntide = { track: track, show: show, play: play };

  document.addEventListener("click", function (event) {
    var el = event.target.closest("[data-ga]");
    if (el) track(el.dataset.ga, { video_id: el.dataset.vid || "", cta_location: el.dataset.loc || "" });
    var button = event.target.closest(".yt-lite button");
    if (button) play(button);

    var swap = event.target.closest("[data-swap]");
    if (swap && show(document.getElementById("flagship") || document.getElementById("soundscape"), swap.dataset.swap)) {
      swap.parentNode.querySelectorAll("[data-swap]").forEach(function (b) { b.setAttribute("aria-pressed", b === swap); });
    }

    var filter = event.target.closest("[data-filter]");
    if (filter) {
      filter.parentNode.querySelectorAll("[data-filter]").forEach(function (b) { b.setAttribute("aria-pressed", b === filter); });
      document.querySelectorAll("#sessions > li").forEach(function (li) {
        li.hidden = li.dataset.tags.split(" ").indexOf(filter.dataset.filter) < 0;
      });
    }
  });

  // The popover opens without script; this only places it under its button and mirrors its state.
  var menu = document.getElementById("guides");
  var menuButton = document.querySelector(".menu-button");
  menu.addEventListener("toggle", function (event) {
    var open = event.newState === "open";
    menuButton.setAttribute("aria-expanded", open);
    if (!open) return;
    var r = menuButton.getBoundingClientRect();
    menu.style.top = r.bottom + scrollY + 4 + "px";
    menu.style.left = Math.max(8, Math.min(r.left, innerWidth - menu.offsetWidth - 8)) + "px";
  });

  // Live window: 08:00-19:15 America/New_York, every day.
  function liveNow() {
    var parts = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric", minute: "numeric", hourCycle: "h23" }).formatToParts(new Date());
    var get = function (type) { return Number(parts.find(function (p) { return p.type === type; }).value); };
    var minutes = get("hour") * 60 + get("minute");
    return minutes >= 480 && minutes < 1155;
  }
  if (liveNow()) {
    document.querySelector(".live-dot").hidden = false;
    document.querySelectorAll("[data-live-status]").forEach(function (el) { el.textContent = "● LIVE NOW — 50/10 Pomodoro Focus Radio"; });
  }
})();
