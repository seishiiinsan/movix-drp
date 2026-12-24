// Fusionne l'état de la page Movix (cadre principal) et du lecteur vidéo (peut être dans un iframe),
// puis l'envoie à l'agent local (127.0.0.1:47321). Ne transmet rien pour les onglets hors movix.ninja.
const api = typeof browser !== "undefined" ? browser : chrome;
const tabs = {};
function isMovix(url) {
  try { const h = new URL(url).hostname; return h === "movix.ninja" || h.endsWith(".movix.ninja"); } catch (e) { return false; }
}
api.runtime.onMessage.addListener((msg, sender) => {
  if (!msg || msg.type !== "state" || !sender.tab) return;
  const st0 = msg.state || {};
  const okTop = sender.frameId === 0 ? isMovix(sender.url || st0.url) : (isMovix(sender.tab.url) || isMovix("https://" + (st0.topHost || "x")));
  if (!okTop) return;
  const t = (tabs[sender.tab.id] = tabs[sender.tab.id] || { page: null, video: null });
  if (sender.frameId === 0) t.page = msg.state;
  if (msg.state.hasVideo) t.video = { ...msg.state, at: Date.now() };
  if (!t.page) return;
  const v = t.video && Date.now() - t.video.at < 15000 ? t.video : null;
  const merged = { ...t.page,
    playing: v ? v.playing : false, current: v ? v.current : null, duration: v ? v.duration : null,
    images: [...(v && v.images ? v.images : []), ...(t.page.images || [])],
    titles: [...(v && v.titles ? v.titles : []), ...(t.page.titles || [])] };
  fetch("http://127.0.0.1:47321/state", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(merged) }).catch(() => {});
});
api.tabs.onRemoved.addListener(id => { delete tabs[id]; });
