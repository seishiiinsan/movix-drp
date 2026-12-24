// Lit le titre de la page et l'état du lecteur vidéo, toutes les 5 s.
const api = typeof browser !== "undefined" ? browser : chrome;
function image() {
  const ms = navigator.mediaSession && navigator.mediaSession.metadata;
  const art = ms && ms.artwork && ms.artwork.length ? ms.artwork[ms.artwork.length - 1].src : null;
  const og = document.querySelector('meta[property="og:image"], meta[name="twitter:image"]');
  const icon = document.querySelector('link[rel="apple-touch-icon"], link[rel~="icon"]');
  const pick = art || (og && og.content) || (icon && icon.href) || null;
  try { return pick ? new URL(pick, location.href).href : null; } catch (e) { return null; }
}
function snapshot() {
  const ms = navigator.mediaSession && navigator.mediaSession.metadata;
  const h1 = document.querySelector("h1");
  const v = [...document.querySelectorAll("video")].find(x => x.readyState > 0) || null;
  return {
    title: document.title,
    url: location.href,
    image: image(),
    media: ms ? { title: ms.title, artist: ms.artist, album: ms.album } : null,
    h1: h1 ? h1.textContent.trim().slice(0, 200) : null,
    playing: !!v && !v.paused && !v.ended,
    current: v ? Math.floor(v.currentTime) : null,
    duration: v && isFinite(v.duration) ? Math.floor(v.duration) : null,
  };
}
function send() { try { api.runtime.sendMessage({ type: "state", state: snapshot() }); } catch (e) {} }
send();
setInterval(send, 5000);
document.addEventListener("visibilitychange", send);
