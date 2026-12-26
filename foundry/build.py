"""Costruisce il modulo Foundry VTT (V14, sistema dnd5e) a partire dalla guida HTML.

uso: python foundry/build.py [cartella dell'app di Foundry] [cartella Data/modules]
Chiudi Foundry prima di lanciarlo: il compendio non si può riscrivere mentre è aperto.
"""
import hashlib, html, json, os, re, shutil, string, subprocess, sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
LOCAL = Path(os.environ.get("LOCALAPPDATA", ""))
APP = Path(sys.argv[1]) if len(sys.argv) > 1 else LOCAL / "Programs/Foundry Virtual Tabletop/resources/app"
OUT = (Path(sys.argv[2]) if len(sys.argv) > 2 else LOCAL / "FoundryVTT/Data/modules") / "eclissi-di-lunargenta"
MOD = "modules/eclissi-di-lunargenta"
STATS = {"coreVersion": "14.370", "systemId": "dnd5e", "systemVersion": "6.1.2"}
SRD = {"shadow": "mmShadow00000000", "specter": "mmSpecter0000000", "ghost": "mmGhost000000000", "wraith": "mmWraith00000000",
       "shield guardian": "mmShieldGuardian", "animated armor": "mmAnimatedArmor0"}
A62 = string.ascii_letters + string.digits


def fid(key):
    """Id di 16 caratteri, stabile tra una build e l'altra: i link restano validi dopo un aggiornamento."""
    n = int(hashlib.sha1(key.encode()).hexdigest(), 16)
    return "".join(A62[(n // 62 ** i) % 62] for i in range(16))


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def one(s, a, b):
    assert s.count(a) == 1, (s.count(a), a)
    return s.replace(a, b)


G = (ROOT / "adunata-degli-elfi.html").read_text(encoding="utf-8")
# Frasi che parlano della pagina web: in Foundry direbbero il falso.
G = one(G, "Toccalo per aprirlo grande, da solo, e mostralo", "Mostralo")
G = one(G, " I file sono nella cartella <code>mappe/storia</code>.", "")
G, n = re.subn(r", nel file (<a href=\"personaggi-pronti\.html\"[^>]*>)personaggi-pronti\.html</a>,", r" (\1qui le schede</a>)", G)
assert n == 1
F = {t: fid("folder" + t) for t in ("JournalEntry", "Actor", "Item", "Scene")}
PREGEN = fid("entry/pregens")

# --- Scene: una per mappa dei giocatori (100 px per casella, 1,5 m) -----------------------------------------------
MAPS = {  # caselle (larghezza, altezza) -> file e nome
    (18, 14): ("1-antico-della-guerra", "B3. L'Antico della Guerra"),
    (20, 14): ("2-agguato-notturno", "B6b. L'agguato notturno"),
    (14, 14): ("3-torre-di-velor", "C2. La torre di Velor"),
    (16, 16): ("4-radura-dei-morti", "C4b. La radura dei morti"),
    (22, 16): ("5-giardino-di-suramar", "D1 e D2. Il giardino di Suramar"),
    (36, 14): ("6-passaggio-tetro", "D3. Il Passaggio Tetro"),
    (16, 12): ("7-sentiero-dell-alba", "E2a ed E3. Il Sentiero dell'Alba"),
    (14, 10): ("8-infermeria", "E2b. L'infermeria"),
    (12, 12): ("9-cristallo", "E2c. Il cristallo"),
}
SCENE_PAGE = {}  # file -> (entry, pagina) dove compare la mappa del master

# --- Diario: una voce per sezione della guida, una pagina per scena -----------------------------------------------
entries, IDMAP = [], {}
for sec, body in re.findall(r'<section class="band[^"]*" id="([^"]+)">\s*<div class="in">(.*?)</div>\s*</section>', G, re.S):
    h2 = re.search(r"<h2[^>]*>(.*?)</h2>", body, re.S)
    parts = re.split(r"(<h[34][^>]*>.*?</h[34]>)", body[h2.end():], flags=re.S)
    eid = fid("entry/" + sec)
    pages = [{"name": "Panoramica" if len(parts) > 1 else text(h2[1]), "level": 1, "raw": parts[0], "ids": [sec]}]
    for head, raw in zip(parts[1::2], parts[2::2]):
        hid = re.search(r'id="([^"]+)"', head)
        pages.append({"name": text(head), "level": 1 if head.startswith("<h3") else 2, "raw": raw, "ids": [hid[1]] if hid else []})
    pages = [p for p in pages if text(p["raw"]) or "<svg" in p["raw"] or "<img" in p["raw"]]
    for i, p in enumerate(pages):
        p["_id"] = fid(f"page/{sec}/{i}")
        for x in p["ids"] + re.findall(r'id="([^"]+)"', p["raw"]):
            IDMAP.setdefault(x, (eid, p["_id"]))
    IDMAP[sec] = (eid, pages[0]["_id"])
    entries.append({"sec": sec, "_id": eid, "name": text(h2[1]), "pages": pages})


def link(target, label):
    return "@UUID[%s]{%s}" % (target, text(label).replace("}", ")"))


def page_link(m):
    hit = IDMAP.get(m[1])
    return link("JournalEntry.%s.JournalEntryPage.%s" % hit, m[2]) if hit else m[2]


def svg_to_img(sec, entry, page):
    def sub(m):
        w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', m[1]).groups())
        alt = html.escape(text(re.search(r'aria-label="([^"]*)"', m[1])[1]) if "aria-label" in m[1] else "", quote=True)
        if w == 1000:  # mappa della trama dell'arco
            return f'<img src="{MOD}/assets/trame/{sec}.svg" alt="{alt}">'
        name = MAPS[(w, h)][0]
        SCENE_PAGE[name] = (entry, page)
        return f'<img src="{MOD}/assets/master/{name}.svg" alt="{alt}"><!--S:{name}-->'
    return sub


def combat_links(s):
    """In ogni riquadro di scontro aggiunge i link alle schede dei mostri originali che nomina."""
    out, pos = "", 0
    for m in re.finditer(r'<div class="box combat">', s):
        depth, i = 1, m.end()
        while depth:  # cerca il </div> che chiude il riquadro
            n = re.compile(r"<(/?)div\b").search(s, i)
            depth += -1 if n[1] else 1
            i = n.end()
        end = i - len("</div")
        names = [a for a in ACTORS if a["name"].split()[0].rstrip(",") in s[m.end():end]]
        extra = "<p><b>Schede:</b> %s</p>" % ", ".join(link("Actor." + a["_id"], a["name"]) for a in names) if names else ""
        out += s[pos:end] + extra
        pos = end
    return out + s[pos:]


def fix(s, sec, entry, page):
    s = re.sub(r'<nav class="scene"[^>]*>.*?</nav>', "", s, flags=re.S)
    s = re.sub(r"<svg([^>]*)>.*?</svg>", svg_to_img(sec, entry, page), s, flags=re.S)
    s = re.sub(r"<!--S:([\w-]+)-->(.*?</figure>)",
               lambda m: m[2] + "<p>%s</p>" % link("Scene." + fid("scene" + m[1]), "Apri la scena per i giocatori"), s, flags=re.S)
    s = re.sub(r'<a href="mappe/storia/[^"]+"[^>]*>(.*?)</a>', r"\1", s, flags=re.S)  # il file si aprirebbe fuori da Foundry
    s = s.replace('src="mappe/storia/', f'src="{MOD}/assets/storia/')
    s = re.sub(r'<a href="#([^"]+)">(.*?)</a>', page_link, s, flags=re.S)
    s = re.sub(r'<a href="personaggi-pronti\.html[^>]*>(.*?)</a>', lambda m: link("JournalEntry." + PREGEN, m[1]), s, flags=re.S)
    s = re.sub(r"\(<i>(%s)</i>\)" % "|".join(SRD), lambda m: "(%s)" % link("Compendium.dnd5e.actors24.Actor." + SRD[m[1].lower()], m[1]), s, flags=re.I)
    s = combat_links(s)
    return f'<div class="ade">{s.strip()}</div>'


# --- Mostri originali (Appendice 2) --------------------------------------------------------------------------------
ABS = ("str", "dex", "con", "int", "wis", "cha")
BOX = {text(t): b for t, b in re.findall(r'<div class="box stat"><p class="t">(.*?)</p>(.*?)</div>', G, re.S)}
RECHARGE = {"max": "1", "spent": 0, "recovery": [{"period": "recharge", "formula": "5", "type": "recoverAll"}]}
DAILY = {"max": "1", "spent": 0, "recovery": [{"period": "day", "type": "recoverAll"}]}


def dmg(n, d, bonus, kind):
    return {"number": n, "denomination": d, "bonus": str(bonus) if bonus else "", "types": [kind]}


def attack(bonus, kind, rng, parts):
    return {"type": "attack", "activation": {"type": "action"}, "range": {"value": str(rng), "units": "m"},
            "target": {"affects": {"count": "1", "type": "creature"}},
            "attack": {"ability": "none", "bonus": str(bonus), "flat": True, "type": {"value": kind, "classification": "weapon"}},
            "damage": {"includeBase": False, "parts": parts}}


def save(ability, dc, parts=(), shape=None, size=None, rng=None, activation="action", uses=True):
    return {"type": "save", "activation": {"type": activation},
            "consumption": {"targets": [{"type": "itemUses", "value": "1"}] if uses else []},
            "range": {"value": str(rng), "units": "m"} if rng else {"units": "self"},
            "target": {"template": {"type": shape or "", "size": str(size or ""), "units": "m"}, "affects": {"type": "creature"}},
            "save": {"ability": [ability], "dc": {"calculation": "", "formula": str(dc)}},
            "damage": {"onSave": "half" if parts else "none", "parts": list(parts)}}


def utility(activation):
    return {"type": "utility", "activation": {"type": activation}}


def npc(name, ctype, size, align, cr, ac, hp, formula, speeds, abil, powers, saves=(), skills=(), dr=(), dv=(), ci=(),
        senses=None, init="", legact=0, legres=0, hover=False):
    box = BOX[name]
    assert f"<b>CA</b> {ac}." in box and f"<b>PF</b> {hp} ({formula})" in box, name
    aid, items = fid("actor" + name), []
    for i, (pname, activity, uses) in enumerate(powers):
        m = re.search(r"<p><b>%s[^<]*</b>(.*?)</p>" % re.escape(pname), box, re.S)
        assert m, (name, pname)
        for a in [activity] if activity else []:  # la scheda del modulo deve dire quello che dice la guida
            a["_id"] = fid(aid + pname)
            if a["type"] == "attack":
                assert f'+{a["attack"]["bonus"]},' in m[1], (name, pname)
            if a["type"] == "save":
                assert f'CD {a["save"]["dc"]["formula"]}' in m[1], (name, pname)
            for p in a.get("damage", {}).get("parts", []):
                assert f'{p["number"]}d{p["denomination"]}{"+" + p["bonus"] if p["bonus"] else ""})' in m[1], (name, pname, p)
        items.append({"_id": fid(aid + "item" + pname), "name": pname, "type": "feat", "sort": (i + 1) * 100000,
                      "img": "icons/svg/sword.svg" if activity and activity["type"] == "attack" else "icons/svg/aura.svg",
                      "system": {"description": {"value": f"<p>{m[1].strip()}</p>"}, "type": {"value": "monster"},
                                 "activities": {activity["_id"]: activity} if activity else {}, "uses": uses or {}},
                      "effects": [], "flags": {}, "ownership": {"default": 0}, "_stats": STATS})
    side = 2 if size == "lg" else 1
    return {"_id": aid, "name": name, "type": "npc", "img": "icons/svg/mystery-man.svg", "folder": F["Actor"], "sort": 0,
            "system": {
                "abilities": {k: {"value": v, "proficient": int(k in saves)} for k, v in zip(ABS, abil)},
                "attributes": {"ac": {"calc": "flat", "flat": ac}, "hp": {"value": hp, "max": hp, "formula": formula},
                               "movement": {"speeds": {k: str(v) for k, v in speeds.items()}, "units": "m", "hover": hover},
                               "senses": {"ranges": senses or {}, "units": "m"}, "init": {"bonus": init}},
                "details": {"cr": cr, "type": {"value": ctype}, "alignment": align,
                            "biography": {"value": f'<div class="ade"><div class="box stat">{box}</div></div>'}},
                "traits": {"size": size, "dr": {"value": list(dr)}, "dv": {"value": list(dv)}, "ci": {"value": list(ci)}},
                "skills": {k: {"value": 1, "ability": {"dec": "cha", "ste": "dex"}[k]} for k in skills},  # senza, dnd5e usa la Destrezza
                "resources": {"legact": {"max": legact}, "legres": {"max": legres}},
                "source": {"custom": "Adunata degli Elfi", "rules": "2024"}},
            "items": items, "effects": [], "flags": {}, "ownership": {"default": 0}, "_stats": STATS,
            "prototypeToken": {"name": name, "width": side, "height": side, "disposition": -1, "displayName": 20, "displayBars": 20,
                               "bar1": {"attribute": "attributes.hp"}, "texture": {"src": "icons/svg/mystery-man.svg"}}}


ACTORS = [
    npc("Gemma di Guerra", "plant", "med", "Senza allineamento", 1, 13, 27, "5d8+5", {"walk": 6}, (14, 8, 12, 4, 10, 5), [
        ("Frusta di rovi", attack(4, "melee", 3, [dmg(1, 8, 2, "piercing")]), None)], dv=["fire"]),
    npc("Evocatore del Vuoto", "humanoid", "med", "Neutrale malvagio", 3, 13, 60, "11d8+11", {"walk": 9}, (10, 14, 12, 12, 12, 16), [
        ("Multiattacco", None, None),
        ("Dardo del Vuoto", attack(5, "ranged", 27, [dmg(2, 8, 3, "necrotic")]), None),
        ("Morsa oscura", save("wis", 13, [dmg(3, 8, 0, "psychic")], "sphere", 3, 18), RECHARGE)],
        skills=["dec"], dr=["necrotic"], senses={"darkvision": 18}),
    npc("Oglok lo Spezzavuoto", "giant", "lg", "Caotico malvagio", 5, 14, 114, "12d10+48", {"walk": 12}, (20, 8, 18, 7, 10, 12), [
        ("Multiattacco", None, None),
        ("Mazza del Vuoto", attack(8, "melee", 3, [dmg(2, 8, 5, "bludgeoning"), dmg(1, 6, 0, "necrotic")]), None),
        ("Schianto", save("str", 16, [dmg(6, 6, 0, "force")], "cone", 4.5), RECHARGE)],
        saves=["con"], senses={"darkvision": 18}),
    npc("Gulkat l'Infiltrato", "giant", "lg", "Neutrale malvagio", 5, 15, 105, "14d10+28", {"walk": 12}, (18, 16, 14, 16, 12, 14), [
        ("Volto rubato", utility("action"), None),
        ("Multiattacco", None, None),
        ("Lama del Crepuscolo", attack(7, "melee", 3, [dmg(1, 10, 4, "slashing"), dmg(2, 6, 0, "necrotic")]), None),
        ("Passo del Crepuscolo", utility("bonus"), None),
        ("Mille facce", save("int", 14, (), "radius", 9), DAILY)],
        skills=["ste", "dec"], senses={"darkvision": 18}),
    npc("Nal'thuriss, Araldo della Schiera", "aberration", "med", "Neutrale malvagia", 9, 16, 153, "18d8+72", {"walk": 9, "fly": 9},
        (10, 16, 18, 16, 14, 20), [
        ("Resistenza Leggendaria", None, None),
        ("Multiattacco", None, None),
        ("Lancia d'Eclissi", attack(9, "ranged", 36, [dmg(2, 8, 5, "necrotic")]), None),
        ("Eclissi", save("con", 17, [dmg(8, 8, 0, "necrotic")], "sphere", 6, 27), RECHARGE),
        ("Voce dei delusi", save("wis", 17, (), None, None, 18, "reaction", uses=False), None),
        ("Azioni leggendarie", None, None)],
        saves=["con", "wis"], dr=["necrotic", "psychic"], ci=["charmed", "frightened"], senses={"blindsight": 18},
        init="4", legact=3, legres=1, hover=True),  # iniziativa +7 = Des +3 e bonus di competenza +4
]
assert len(ACTORS) == len(BOX)

# --- Personaggi non giocanti (Appendice 1): scheda senza statistiche, solo profilo e segnalino ----------------------
PNG_FOLDER = fid("folder/png")
PNG_ENTRY = next(e for e in entries if e["sec"] == "png")
PNGS, PAGE_ACTORS = [], {}


def png(name, bio):
    PNGS.append({"_id": fid("png" + name), "name": name, "type": "npc", "img": "icons/svg/mystery-man.svg", "folder": PNG_FOLDER, "sort": 0,
                 "system": {"details": {"cr": 0, "type": {"value": "humanoid"}, "biography": {"value": bio}},
                            "source": {"custom": "Adunata degli Elfi", "rules": "2024"}},
                 "items": [], "effects": [], "flags": {}, "ownership": {"default": 0}, "_stats": STATS,
                 "prototypeToken": {"name": name, "actorLink": True, "disposition": 1, "displayName": 30,
                                    "texture": {"src": "icons/svg/mystery-man.svg"}}})
    return PNGS[-1]


for p in PNG_ENTRY["pages"]:
    here = "<p>%s</p>" % link("JournalEntry.%s.JournalEntryPage.%s" % (PNG_ENTRY["_id"], p["_id"]), "Apri nel diario")
    if p["level"] == 2:  # un profilo: mostro già schedato, oppure uno o due PNG («Rommath e Umbric»)
        first = p["name"].split()[0].rstrip(",")
        PAGE_ACTORS[p["_id"]] = ([a for a in ACTORS if a["name"].split()[0].rstrip(",") == first]
                                 or [png(n, fix(p["raw"], "png", PNG_ENTRY["_id"], p["_id"]) + here) for n in p["name"].split(" e ")])
    elif p["name"] == "PNG di supporto":
        for name, who, how in re.findall(r"<tr><td[^>]*><b>(.*?)</b></td><td[^>]*>(.*?)</td><td[^>]*>(.*?)</td></tr>", p["raw"]):
            a = png(name, f"<p><b>Chi è.</b> {who}.</p><p><b>Come recitarlo.</b> {how}.</p>{here}")
            p["raw"] = one(p["raw"], f"<b>{name}</b></td>", "<b>%s</b></td>" % link("Actor." + a["_id"], name))
assert len(PNGS) == 18 and len(PAGE_ACTORS) == 11, (len(PNGS), len(PAGE_ACTORS))

# --- Ritratti: screenshot da Wowhead in mappe/ritratti; per chi non ne ha, le illustrazioni incluse in dnd5e ---------
ART_DND = {"Cyrna": "humanoid/Scout", "Saelith": "undead/Ghost", "Nal'thuriss, Araldo della Schiera": "aberration/LightDevourer",
           "Evocatore del Vuoto": "humanoid/CultFanatic", "Gemma di Guerra": "plant/TwigBlight"}
STEMS = [f.stem for f in (ROOT / "mappe/ritratti").glob("*.jpg")]
for a in ACTORS + PNGS:
    if a["name"] in ART_DND:
        a["img"] = token = f"systems/dnd5e/tokens/{ART_DND[a['name']]}.webp"
        assert (OUT.parent.parent / token).is_file(), token
    else:
        slug = re.sub(r"[^a-z]+", "-", a["name"].lower()).strip("-")
        stem, = [x for x in STEMS if slug.startswith(x)]
        a["img"], token = f"{MOD}/assets/ritratti/{stem}.jpg", f"{MOD}/assets/ritratti/segnalini/{stem}.jpg"
    a["prototypeToken"]["texture"]["src"] = token

# --- Tesori (Appendice 3) ------------------------------------------------------------------------------------------
TREASURE = dict(re.findall(r"<p><b>([^<]+)</b> (\(.*?)</p>", next(e for e in entries if e["sec"] == "tesori")["pages"][0]["raw"], re.S))
LONG_REST = {"max": "1", "spent": 0, "recovery": [{"period": "lr", "type": "recoverAll"}]}


def item(name, kind, system, extra=""):
    desc = f"<p>{TREASURE[name]}</p>{extra}"
    return {"_id": fid("item" + name), "name": name, "type": kind, "img": "icons/svg/item-bag.svg", "folder": F["Item"], "sort": 0,
            "system": {"description": {"value": desc}, "source": {"custom": "Adunata degli Elfi", "rules": "2024"}, "properties": ["mgc"],
                       "quantity": 1, **system},
            "effects": [], "flags": {}, "ownership": {"default": 0}, "_stats": STATS}


def wondrous(attunement):
    return {"type": {"value": "wondrous"}, "rarity": "uncommon", "rarities": ["uncommon"], "attunement": attunement, "uses": LONG_REST}


ITEMS = [
    item("Ghianda di Baobob", "equipment", wondrous(""), "<p>%s</p>" % link("Actor." + ACTORS[0]["_id"], "Gemma di Guerra")),
    item("Fermaglio di Anasterian", "equipment", wondrous("required")),
    item("Maschera della Ronda Notturna", "equipment", wondrous("required")),
    item("Arma dell'Adunata", "weapon", {
        "type": {"value": "martialM", "baseItem": "longsword"}, "rarity": "rare", "rarities": ["rare"], "attunement": "required",
        "magicalBonus": "1", "properties": ["mgc", "ver"], "range": {"reach": 1.5, "units": "m"},
        "damage": {"base": dmg(1, 8, 0, "slashing"), "versatile": dmg(1, 10, 0, "slashing")},
        "activities": {fid("arma/attacco"): {"_id": fid("arma/attacco"), "type": "attack", "activation": {"type": "action"},
                                              "attack": {"type": {"value": "melee", "classification": "weapon"}},
                                              "damage": {"includeBase": True, "parts": []}}}},
        "<p><i>Nel modulo è una spada lunga: cambia arma di base e danni per darle la forma scelta dal giocatore.</i></p>"),
]
assert len(ITEMS) == len(TREASURE)

# --- Pagine speciali -----------------------------------------------------------------------------------------------
V = json.loads(re.search(r"const V=(\[\[.*?\]\]);", G, re.S)[1])
P = {"K": "Kaldorei", "Q": "Quel'dorei", "S": "Shal'dorei"}


def fiducia_fallback(_=None):
    """Elenco statico: si legge anche se lo script del modulo non parte."""
    rows = "".join("<li>%s <b>%s</b></li>" % (html.escape(t), ", ".join(f"{P[p]} {n:+d}" for p, n in e.items()) or "Favore") for _, t, e in V)
    return f'<div class="ade-fiducia"><ul>{rows}</ul></div>'


journal = []
for n, e in enumerate(entries):
    pages = []
    for i, p in enumerate(e["pages"]):
        s = p["raw"]
        if p["_id"] in PAGE_ACTORS:
            s = "<p><b>Scheda:</b> %s</p>" % ", ".join(link("Actor." + a["_id"], a["name"]) for a in PAGE_ACTORS[p["_id"]]) + s
        if e["sec"] == "fiducia" and 'id="tot"' in s:
            s = re.sub(r'<div id="tot".*?</button>', fiducia_fallback, s, count=1, flags=re.S)
        if e["sec"] == "statistiche":
            for a in ACTORS:
                s = one(s, f'<p class="t">{html.escape(a["name"], quote=False)}</p>',
                        '<p class="t">%s</p>' % link("Actor." + a["_id"], a["name"]))
        if e["sec"] == "tesori":
            for it in ITEMS:
                s = one(s, f'<b>{it["name"]}</b>', "<b>%s</b>" % link("Item." + it["_id"], it["name"]))
        if e["sec"] == "mappe":
            s = ("<p>Ogni mappa è una scena già pronta: immagine per i giocatori, griglia da 100 pixel, una casella da 1,5 metri. "
                 "Non ci sono muri né luci: aggiungili tu se li vuoi. Qui sotto trovi le versioni per il master, con le posizioni.</p>"
                 + "".join(f'<h3>{html.escape(name)}</h3><p>{link("Scene." + fid("scene" + f), "Apri la scena per i giocatori")}</p>'
                           f'<figure><img src="{MOD}/assets/master/{f}.svg" alt="{html.escape(name, quote=True)}"></figure>'
                           for f, name in MAPS.values()))
        pages.append({"_id": p["_id"], "name": p["name"][:120], "type": "text", "title": {"show": True, "level": p["level"]},
                      "text": {"content": fix(s, e["sec"], e["_id"], p["_id"]), "format": 1}, "sort": (i + 1) * 100000,
                      "ownership": {"default": -1}, "flags": {}, "_stats": STATS})
    journal.append({"_id": e["_id"], "name": e["name"], "pages": pages, "folder": F["JournalEntry"], "sort": (n + 1) * 100000,
                    "ownership": {"default": 0}, "flags": {}, "_stats": STATS})

PG = (ROOT / "personaggi-pronti.html").read_text(encoding="utf-8")
pg_pages = []
for i, (key, art) in enumerate(re.findall(r'<article id="(\w+)">(.*?)</article>', PG, re.S)):
    h2 = re.search(r"<h2[^>]*>(.*?)</h2>", art, re.S)
    body = re.sub(r"<a [^>]*>(.*?)</a>", r"\1", art[:h2.start()] + art[h2.end():], flags=re.S)
    pg_pages.append({"_id": fid("pregen" + key), "name": text(h2[1]), "type": "text", "title": {"show": True, "level": 1},
                     "text": {"content": f'<div class="ade">{body.strip()}</div>', "format": 1}, "sort": (i + 1) * 100000,
                     "ownership": {"default": -1}, "flags": {}, "_stats": STATS})
assert len(pg_pages) == 4
journal.append({"_id": PREGEN, "name": "Personaggi pronti", "pages": pg_pages, "folder": F["JournalEntry"],
                "sort": (len(journal) + 1) * 100000, "ownership": {"default": 0}, "flags": {}, "_stats": STATS})

# --- Scene ---------------------------------------------------------------------------------------------------------
scenes = []
for i, ((w, h), (f, name)) in enumerate(MAPS.items()):
    entry, page = SCENE_PAGE[f]
    src = f"{MOD}/assets/mappe/{f}.png"
    level = fid("level" + f)
    scenes.append({"_id": fid("scene" + f), "name": name, "navigation": False, "navOrder": i, "thumb": src, "width": w * 100, "height": h * 100,
                   "padding": 0, "grid": {"type": 1, "size": 100, "distance": 1.5, "units": "m"}, "tokenVision": False, "fog": {"mode": 0},
                   "levels": [{"_id": level, "name": "Mappa", "background": {"src": src}}], "initialLevel": level,
                   "journal": entry, "journalEntryPage": page, "folder": F["Scene"], "sort": (i + 1) * 100000,
                   "ownership": {"default": 0}, "flags": {}, "_stats": STATS})

# --- Avventura -----------------------------------------------------------------------------------------------------
folders = [{"_id": i, "name": "L'Eclissi di Lunargenta", "type": t, "folder": None, "sorting": "m", "sort": 0, "color": "#8c1126",
            "flags": {}, "_stats": STATS} for t, i in F.items()]
folders.append({**folders[0], "_id": PNG_FOLDER, "name": "Personaggi non giocanti", "type": "Actor", "folder": F["Actor"]})
adventure = {
    "_id": fid("adventure"), "name": "L'Eclissi di Lunargenta", "img": f"{MOD}/assets/storia/01-il-tavolo-del-consiglio.jpg",
    "caption": "<p>Un'avventura amatoriale per D&amp;D 5e (regole 2024) ad Azeroth. 4 personaggi, dal livello 5 al 7, circa 6 sessioni.</p>",
    "description": "<p>Importa l'avventura per avere il diario del master (un capitolo per arco, una pagina per scena), i cinque mostri "
                   "originali, diciotto personaggi non giocanti con segnalino, i quattro tesori e nove scene con le mappe. Comincia da «Prima di cominciare».</p>",
    "journal": journal, "actors": ACTORS + PNGS, "items": ITEMS, "scenes": scenes, "folders": folders,
    "combats": [], "tables": [], "macros": [], "cards": [], "playlists": [], "folder": None, "sort": 0, "flags": {}, "_stats": STATS}

# --- Controlli e scrittura -----------------------------------------------------------------------------------------
blob = json.dumps(adventure, ensure_ascii=False)
known = ({"JournalEntry." + j["_id"] for j in journal} | {f'JournalEntry.{j["_id"]}.JournalEntryPage.{p["_id"]}' for j in journal for p in j["pages"]}
         | {"Actor." + a["_id"] for a in ACTORS + PNGS} | {"Item." + i["_id"] for i in ITEMS} | {"Scene." + s["_id"] for s in scenes}
         | {"Compendium.dnd5e.actors24.Actor." + i for i in SRD.values()})
links = re.findall(r"@UUID\[([^\]]+)\]", blob)
assert not [x for x in links if x not in known], [x for x in links if x not in known][:5]
ids = re.findall(r'"_id": "([^"]+)"', blob)
assert all(len(i) == 16 for i in ids) and len(ids) == len(set(ids)), "id doppi o malformati"
for bad in ("<svg", "<script", "<nav", 'href=\\"mappe', 'href=\\"personaggi', 'href=\\"#'):
    assert bad not in blob, (bad, blob[blob.index(bad) - 200:blob.index(bad) + 200])
files = {x for x in re.findall(r'%s/([^"\\]+)' % MOD, blob)}

shutil.rmtree(OUT, ignore_errors=True)
for sub, pattern in (("mappe", "mappe/*.png"), ("master", "mappe/master/*.svg"), ("trame", "mappe/trame/*.svg"), ("storia", "mappe/storia/*.jpg"),
                     ("ritratti", "mappe/ritratti/*.jpg"), ("ritratti/segnalini", "mappe/ritratti/segnalini/*.jpg")):
    (OUT / "assets" / sub).mkdir(parents=True)
    for f in ROOT.glob(pattern):
        shutil.copy2(f, OUT / "assets" / sub / f.name)
for f in ("module.json", "eclissi.css"):
    shutil.copy2(HERE / f, OUT / f)
(OUT / "eclissi.mjs").write_text(one((HERE / "eclissi.mjs").read_text(encoding="utf-8"), "/*V*/[]", json.dumps(V, ensure_ascii=False)),
                                 encoding="utf-8", newline="\n")
missing = [f for f in files if not (OUT / f).is_file()]
assert not missing, missing
tmp = HERE / "adventure.json"
tmp.write_text(blob, encoding="utf-8")
subprocess.run(["node", str(HERE / "pack.cjs"), str(APP), str(tmp), str(OUT / "packs" / "avventura")], check=True)
tmp.unlink()
print("voci di diario", len(journal), "pagine", sum(len(j["pages"]) for j in journal), "link", len(links),
      "mostri SRD collegati", sum("Compendium" in x for x in links), "file", len(files))
print("modulo in", OUT)
# Pacchetto per la release: lo zip indicato da "download" nel manifesto, con module.json alla radice.
for junk in ("LOCK", "LOG", "LOG.old"):
    (OUT / "packs" / "avventura" / junk).unlink(missing_ok=True)
print("pacchetto in", shutil.make_archive(str(HERE / "eclissi-di-lunargenta"), "zip", OUT))
