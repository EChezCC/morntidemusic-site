// /player/: ?v=<id> swaps the poster (no autoplay); picking a track plays it.
(function () {
  var sessions = JSON.parse(document.getElementById("player-data").textContent);
  var stage = document.getElementById("stage");

  function select(id) {
    if (!Object.prototype.hasOwnProperty.call(sessions, id) || !window.morntide.show(stage, id)) return false;
    document.getElementById("now").textContent = sessions[id].title;
    document.getElementById("with-timer").href = "/pomodoro/?v=" + id;
    document.querySelectorAll("[data-track]").forEach(function (b) { b.setAttribute("aria-current", b.dataset.track === id); });
    return true;
  }

  document.querySelector(".tracks").addEventListener("click", function (event) {
    var track = event.target.closest("[data-track]");
    if (!track || !select(track.dataset.track)) return;
    var button = stage.querySelector(".yt-lite button");
    window.morntide.track("embed_play", { video_id: track.dataset.track, cta_location: "tracklist" });
    window.morntide.play(button);
  });

  var wanted = new URLSearchParams(location.search).get("v");
  if (wanted) select(wanted);
})();
