// Lit le titre de la page et l'état du lecteur vidéo, toutes les 5 s.
const api = typeof browser !== "undefined" ? browser : chrome;
function snapshot() {
  const v = [...document.querySelectorAll("video")].find(x => x.readyState > 0) || null;
  return {
    title: document.title,
    url: location.href,
    playing: !!v && !v.paused && !v.ended,
    current: v ? Math.floor(v.currentTime) : null,
    duration: v && isFinite(v.duration) ? Math.floor(v.duration) : null,
  };
}
function send() { try { api.runtime.sendMessage({ type: "state", state: snapshot() }); } catch (e) {} }
send();
setInterval(send, 5000);
document.addEventListener("visibilitychange", send);
