// Lit le titre de la page et l'état du lecteur vidéo, toutes les 5 s.
const api = typeof browser !== "undefined" ? browser : chrome;
function abs(u) { try { return u ? new URL(u, location.href).href : null; } catch (e) { return null; } }
// Toutes les images candidates, de la plus spécifique à la plus générique.
function images() {
  const out = [];
  const ms = navigator.mediaSession && navigator.mediaSession.metadata;
  if (ms && ms.artwork) [...ms.artwork].reverse().forEach(a => out.push(abs(a.src)));
  document.querySelectorAll("video[poster]").forEach(v => out.push(abs(v.poster)));
  const imgs = [...document.querySelectorAll("img")].map(i => ({ src: abs(i.currentSrc || i.src), area: (i.naturalWidth || 0) * (i.naturalHeight || 0) }))
    .filter(i => i.src && /image\.tmdb\.org|\/t\/p\//.test(i.src));
  imgs.sort((a, b) => b.area - a.area).forEach(i => out.push(i.src));
  document.querySelectorAll('meta[property="og:image"], meta[name="twitter:image"]').forEach(m => out.push(abs(m.content)));
  document.querySelectorAll('link[rel="apple-touch-icon"], link[rel~="icon"]').forEach(l => out.push(abs(l.href)));
  return [...new Set(out.filter(Boolean))].slice(0, 12);
}
function titles() {
  const ms = navigator.mediaSession && navigator.mediaSession.metadata;
  const h1 = document.querySelector("h1");
  const og = document.querySelector('meta[property="og:title"]');
  const alts = [...document.querySelectorAll("img[alt]")]
    .map(i => ({ alt: i.alt.trim(), area: (i.naturalWidth || 0) * (i.naturalHeight || 0), src: i.currentSrc || i.src || "" }))
    .filter(i => i.alt.length > 1 && i.alt.length < 120 && /tmdb|\/t\/p\/|poster/i.test(i.src))
    .sort((a, b) => b.area - a.area).slice(0, 2).map(i => i.alt);
  return [ms && ms.title, h1 && h1.textContent.trim(), og && og.content, ...alts, document.title].filter(Boolean).map(t => t.slice(0, 200));
}
function snapshot() {
  const v = [...document.querySelectorAll("video")].find(x => x.readyState > 0) || null;
  const ms = navigator.mediaSession && navigator.mediaSession.metadata;
  let topHost = null;
  try {
    const o = (location.ancestorOrigins && location.ancestorOrigins.length) ? location.ancestorOrigins[location.ancestorOrigins.length - 1] : document.referrer;
    topHost = o ? new URL(o).hostname : null;
  } catch (e) {}
  return {
    topHost,
    hasVideo: !!v,
    title: document.title,
    titles: titles(),
    url: location.href,
    images: images(),
    media: ms ? { title: ms.title, artist: ms.artist, album: ms.album } : null,
    playing: !!v && !v.paused && !v.ended,
    current: v ? Math.floor(v.currentTime) : null,
    duration: v && isFinite(v.duration) ? Math.floor(v.duration) : null,
  };
}
function relevant() {
  if (window === window.top) return /(^|\.)movix\.ninja$/.test(location.hostname);
  return !!document.querySelector("video");   // iframe du lecteur
}
function send() {
  if (!relevant()) return; try { api.runtime.sendMessage({ type: "state", state: snapshot() }); } catch (e) {} }
send();
setInterval(send, 5000);
document.addEventListener("visibilitychange", send);
