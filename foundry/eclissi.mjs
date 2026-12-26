// Registro della Fiducia: spunte salvate nel mondo, modificabili solo dal master.
const ID = "eclissi-di-lunargenta";
const P = { K: "Kaldorei", Q: "Quel'dorei", S: "Shal'dorei" };
const V = /*V*/[];
const segno = n => (n > 0 ? "+" : "−") + Math.abs(n);

Hooks.once("init", () => game.settings.register(ID, "fiducia", { scope: "world", config: false, type: Array, default: [] }));

Hooks.on("renderJournalEntryPageSheet", (app, el) => {
  const box = el.querySelector?.(".ade-fiducia");
  if ( !box ) return;
  const on = new Set(game.settings.get(ID, "fiducia"));
  const gm = game.user.isGM;
  const draw = () => {
    const tot = Object.entries(P).map(([p, nome]) => {
      const n = V.reduce((s, v) => s + (on.has(v[0]) ? (v[2][p] || 0) : 0), 0);
      return `<div>${nome}<strong>${n}</strong>${n > 3 ? "Convinti" : n > 1 ? "Riluttanti" : "Assenti"}</div>`;
    }).join("");
    const righe = V.map(([i, t, e]) => `<label><input type="checkbox" data-id="${i}"${on.has(i) ? " checked" : ""}${gm ? "" : " disabled"}>
      <span>${foundry.utils.escapeHTML(t)}</span><b>${Object.entries(e).map(([p, n]) => `${P[p]} ${segno(n)}`).join(", ") || "Favore"}</b></label>`).join("");
    box.innerHTML = `<div class="ade-tot">${tot}</div><div class="ade-lista">${righe}</div>${gm ? '<button type="button">Azzera le spunte</button>' : ""}`;
  };
  const save = () => game.settings.set(ID, "fiducia", [...on]);
  box.addEventListener("change", ev => {
    const id = ev.target.dataset?.id;
    if ( !id ) return;
    ev.target.checked ? on.add(id) : on.delete(id);
    draw(); save();
  });
  box.addEventListener("click", async ev => {
    if ( ev.target.tagName !== "BUTTON" ) return;
    const ok = await foundry.applications.api.DialogV2.confirm({ window: { title: "La Fiducia" }, content: "<p>Cancello tutte le spunte?</p>" });
    if ( ok ) { on.clear(); draw(); save(); }
  });
  draw();
});
