// Relaie l'état vers l'agent local (127.0.0.1:47321).
const api = typeof browser !== "undefined" ? browser : chrome;
api.runtime.onMessage.addListener((msg) => {
  if (msg && msg.type === "state") {
    fetch("http://127.0.0.1:47321/state", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(msg.state),
    }).catch(() => {});
  }
});
