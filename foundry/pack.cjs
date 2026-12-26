// Scrive l'avventura nel compendio LevelDB usando la libreria inclusa in Foundry.
// uso: node pack.cjs <cartella app di Foundry> <adventure.json> <cartella del compendio>
const [app, src, out] = process.argv.slice(2);
const { ClassicLevel } = require(app + "/node_modules/classic-level");
const fs = require("fs");
(async () => {
  fs.rmSync(out, { recursive: true, force: true });
  const adv = JSON.parse(fs.readFileSync(src, "utf8"));
  const db = new ClassicLevel(out, { valueEncoding: "json" });
  await db.put(`!adventures!${adv._id}`, adv);
  await db.close();
  const check = new ClassicLevel(out, { valueEncoding: "json" });
  const back = await check.get(`!adventures!${adv._id}`);
  await check.close();
  if ( JSON.stringify(back) !== JSON.stringify(adv) ) throw new Error("il compendio riletto non coincide");
  console.log("compendio scritto:", adv.name, Object.fromEntries(["journal", "actors", "items", "scenes", "folders"].map(k => [k, adv[k].length])));
})();
