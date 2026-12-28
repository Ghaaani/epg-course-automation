// EPG Course Automation: a simulation of the check that runs before an import.
import { pair, parse, expected } from "./pairs.js";

const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");

/* ---------- words ---------- */
const WORDS = {
  fr: {
    skip: "Aller aux leçons",
    title: "Chaque vidéo trouve son PDF avant l’import",
    lead: "Collez les noms des fichiers d’un cours. Les paires s’attachent, et ce qui manque se voit tout de suite.",
    all: "Tout afficher",
    bad: "À vérifier",
    filter: "Filtrer les leçons",
    progress: "Paires prêtes",
    plan: "Copier le plan du module",
    report: "Télécharger le CSV",
    keepnote: "Le plan se colle dans un message ou un e-mail.",
    list: "Liste des fichiers",
    listnote:
      "Un nom par ligne. Seuls les noms sont lus, les fichiers restent sur votre appareil.",
    names: "Noms des fichiers",
    choose: "Choisir mes fichiers",
    ambiguous: "Cas à régler",
    complete: "Exemple complet",
    rule: "Comment une paire est reconnue",
    rule1:
      "Il faut un nom commun, ou un code complet comme EPG_DESIGN_V01. L’ordre des fichiers ne suffit pas, et un numéro isolé ne valide pas deux titres différents.",
    rule2:
      "L’application Windows vérifie aussi le format, la taille et l’intégrité des PDF.",
    foot: "Simulation sans connexion à Drive ni à la plateforme EPG.",
    guide: "Guide complet",
    soundOn: "Son activé",
    soundOff: "Son coupé",
    other: "English",
    ready: (n) =>
      n === 1
        ? "La leçon est prête pour l’import."
        : `Les ${n} leçons sont prêtes pour l’import.`,
    todo: (ok, n, k) =>
      `${ok} ${ok > 1 ? "leçons prêtes" : "leçon prête"} sur ${n}, ${k} ${k > 1 ? "points" : "point"} à régler.`,
    none: "Ajoutez une vidéo et son PDF.",
    nothing: "Rien à vérifier ici.",
    ok: "Prête",
    missing: "PDF manquant",
    two: "Deux PDF possibles",
    many: (n) => `${n} PDF possibles`,
    shared: "PDF partagé entre deux vidéos",
    orphan: "PDF sans vidéo",
    keep: "Garder celui-ci",
    add: "Ajouter ce PDF",
    waits: "Nom attendu",
    remove: "Retirer de la liste",
    attached: "PDF ajouté à la liste",
    kept: "L’autre PDF est retiré de la liste",
    removed: "PDF retiré de la liste",
    undo: "Annuler",
    copied: "Plan copié",
    select: "Copie impossible. Le plan est sélectionné, copiez-le à la main.",
    plantitle: "Plan du module",
    head: ["Vidéo", "PDF", "Statut"],
    file: "controle.csv",
  },
  en: {
    skip: "Skip to the lessons",
    title: "Every video finds its PDF before the import",
    lead: "Paste the file names of a course. Pairs clip together, and what is missing shows at once.",
    all: "Show all",
    bad: "To check",
    filter: "Filter the lessons",
    progress: "Pairs ready",
    plan: "Copy the module plan",
    report: "Download the CSV",
    keepnote: "Paste the plan into a message or an email.",
    list: "File list",
    listnote:
      "One name per line. Only the names are read, the files stay on your device.",
    names: "File names",
    choose: "Choose my files",
    ambiguous: "Case to solve",
    complete: "Complete example",
    rule: "How a pair is recognised",
    rule1:
      "It takes a shared name, or a full code such as EPG_DESIGN_V01. The order of the files is not enough, and a lone number never joins two different titles.",
    rule2:
      "The Windows app also checks the format, size and integrity of each PDF.",
    foot: "A simulation, with no connection to Drive or to the EPG platform.",
    guide: "English guide",
    soundOn: "Sound on",
    soundOff: "Sound off",
    other: "Français",
    ready: (n) =>
      n === 1
        ? "The lesson is ready to import."
        : `All ${n} lessons are ready to import.`,
    todo: (ok, n, k) =>
      `${ok} of ${n} lessons ready, ${k} ${k > 1 ? "points" : "point"} to solve.`,
    none: "Add a video and its PDF.",
    nothing: "Nothing to check here.",
    ok: "Ready",
    missing: "PDF missing",
    two: "Two possible PDFs",
    many: (n) => `${n} possible PDFs`,
    shared: "PDF shared by two videos",
    orphan: "PDF without a video",
    keep: "Keep this one",
    add: "Add this PDF",
    waits: "Expected name",
    remove: "Remove from the list",
    attached: "PDF added to the list",
    kept: "The other PDF is off the list",
    removed: "PDF removed from the list",
    undo: "Undo",
    copied: "Plan copied",
    select: "Could not copy. The plan is selected, copy it by hand.",
    plantitle: "Module plan",
    head: ["Video", "PDF", "Status"],
    file: "check.csv",
  },
};
const GUIDES = {
  fr: "https://github.com/Ghaaani/epg-course-automation/blob/main/docs/GUIDE.md",
  en: "https://github.com/Ghaaani/epg-course-automation/blob/main/README.en.md",
};

/* ---------- examples ---------- */
const units = [
  "Composition",
  "Typographie",
  "Couleur",
  "Grille",
  "Illustration",
  "Projet_final",
];
const complete = units.flatMap((t, i) => [
  `EPG_DESIGN_V0${i + 1}_FR.mp4`,
  `EPG_DESIGN_V0${i + 1}_${t}.pdf`,
]);
const broken = [
  ...complete.slice(0, -1),
  "EPG_DESIGN_V01_Doublon.pdf",
  "EPG_MATH_V02_Exemple.pdf",
];

/* ---------- what stays between visits ---------- */
const KEY = "epg.course.check.1";
let kept = {};
try {
  kept = JSON.parse(localStorage.getItem(KEY)) || {};
} catch {}
let lang = new URLSearchParams(location.search).get("lang") || kept.lang;
if (!(lang in WORDS)) lang = "fr";
const t = (key) => WORDS[lang][key];
let sound = false;
function save() {
  try {
    localStorage.setItem(
      KEY,
      JSON.stringify({ lang, names: $("names").value }),
    );
  } catch {}
}

/* ---------- small feedback ---------- */
let timer;
function toast(message, undo) {
  const box = $("toast");
  box.textContent = message;
  if (undo) {
    const b = document.createElement("button");
    b.textContent = t("undo");
    b.onclick = () => {
      box.hidden = true;
      undo();
    };
    box.append(b);
  }
  box.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => (box.hidden = true), undo ? 7000 : 3000);
}
// The clip closing: two short metal ticks, made here, so no file is loaded.
let audio;
function clipSound(times = 1) {
  if (!sound) return;
  try {
    audio ??= new AudioContext();
    audio.resume();
    for (let n = 0; n < times; n++)
      for (const [at, hz] of [
        [0, 2600],
        [0.045, 1900],
      ]) {
        const start = audio.currentTime + n * 0.09 + at;
        const o = audio.createOscillator();
        const g = audio.createGain();
        o.type = "triangle";
        o.frequency.value = hz;
        g.gain.setValueAtTime(0.09, start);
        g.gain.exponentialRampToValueAtTime(0.0001, start + 0.05);
        o.connect(g).connect(audio.destination);
        o.start(start);
        o.stop(start + 0.06);
      }
  } catch {}
}

/* ---------- the desk ---------- */
const CLIP =
  '<svg class="clip" viewBox="0 0 24 52" aria-hidden="true"><path pathLength="1" d="M5 14v26a7 7 0 0 0 14 0V11a5 5 0 0 0-10 0v26a2.5 2.5 0 0 0 5 0V15"/></svg>';
const PLAY =
  '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M7 5l8 5-8 5z"/></svg>';
const sheet = (name, extra = "") =>
  `<div class="sheet"><i aria-hidden="true"></i>${file(name)}${extra}</div>`;
// File names break after an underscore, never in the middle of ".pdf".
const file = (name) =>
  `<span class="file">${esc(name).replaceAll("_", "_<wbr>")}</span>`;
const button = (act, name, key) =>
  `<button data-act="${act}" data-name="${esc(name)}">${t(key)}</button>`;

let rows = [];
let before = new Set(); // the pairs that were already clipped, so only new ones move

function draw() {
  rows = pair(parse($("names").value));
  const lessons = rows.filter((o) => o.status !== "orphan");
  const ok = lessons.filter((o) => o.status === "ok").length;
  const open = rows.length - ok;
  $("bar").max = lessons.length || 1;
  $("bar").value = ok;
  $("result").textContent = !rows.length
    ? t("none")
    : open
      ? t("todo")(ok, lessons.length, open)
      : t("ready")(ok);
  document.body.classList.toggle("done", rows.length > 0 && !open);
  $("report").disabled = $("plan").disabled = !rows.length;

  const list = rows.filter(
    (o) => $("filter").value === "all" || o.status !== "ok",
  );
  const now = new Set();
  let fresh = 0;
  $("rows").innerHTML =
    list
      .map((o) => {
        const id = o.video + "|" + o.pdfs[0];
        let move = "";
        if (o.status === "ok") {
          now.add(id);
          if (!before.has(id)) move = ` new" style="--i:${fresh++}`;
        }
        const left = o.video
          ? `<div class="film">${PLAY}${file(o.video)}</div>`
          : '<div class="film none" aria-hidden="true"></div>';
        const right =
          o.status === "ok"
            ? CLIP + sheet(o.pdfs[0])
            : o.status === "missing"
              ? `<div class="sheet hole"><small>${t("waits")}</small>${file(expected(o.video))}${button("add", o.video, "add")}</div>`
              : o.status === "orphan"
                ? sheet(o.pdfs[0], button("remove", o.pdfs[0], "remove"))
                : `<div class="pick">${o.pdfs
                    .map((p) =>
                      sheet(
                        p,
                        o.pdfs.length > 1 ? button("keep", p, "keep") : "",
                      ),
                    )
                    .join("")}</div>`;
        const say =
          o.status === "ambiguous"
            ? o.pdfs.length > 2
              ? t("many")(o.pdfs.length)
              : o.pdfs.length === 2
                ? t("two")
                : t("shared")
            : t(o.status);
        return `<li class="${o.status}${move}" data-video="${esc(o.video)}">${left}<div class="join">${right}</div><strong>${say}</strong></li>`;
      })
      .join("") ||
    `<li class="empty">${rows.length ? t("nothing") : t("none")}</li>`;
  // A filtered view must not forget the pairs it hides.
  before = new Set(
    rows.filter((o) => o.status === "ok").map((o) => o.video + "|" + o.pdfs[0]),
  );
  if (fresh) clipSound(Math.min(fresh, 6));
  save();
}
function use(names) {
  $("names").value = names.join("\n");
  $("filter").value = "all";
  draw();
}

$("rows").onclick = (e) => {
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const was = $("names").value;
  const names = parse(was);
  const { act, name } = b.dataset;
  const video = b.closest("li").dataset.video;
  if (act === "add") names.push(expected(name));
  if (act === "remove") names.splice(names.indexOf(name), 1);
  if (act === "keep") {
    // Also when the same name was pasted twice: one copy stays.
    const row = rows.find((o) => o.video === video);
    const first = names.indexOf(row.pdfs[0]);
    for (const p of row.pdfs) names.splice(names.indexOf(p), 1);
    names.splice(first, 0, name);
  }
  use(names);
  toast(t({ add: "attached", remove: "removed", keep: "kept" }[act]), () => {
    $("names").value = was;
    draw();
  });
  // Next open point, or the plan when everything is ready.
  ($("rows").querySelector("[data-act]") || $("plan")).focus();
};

let wait;
$("names").oninput = () => {
  clearTimeout(wait);
  wait = setTimeout(draw, 160);
};
$("filter").onchange = draw;
$("files").onchange = (e) => {
  if (e.target.files.length) use([...e.target.files].map((f) => f.name));
  e.target.value = "";
};
$("good").onclick = () => use(complete);
$("bad").onclick = () => use(broken);

/* ---------- something to keep ---------- */
function planText() {
  const label = (o) =>
    o.status === "ok" ? "✓" : o.status === "ambiguous" ? "?" : "✗";
  return [
    t("plantitle") + ". " + $("result").textContent,
    "",
    ...rows.map(
      (o) =>
        `${label(o)} ${o.video ? o.video + " + " : ""}${o.pdfs.join(" / ") || t("missing")}${o.status === "orphan" ? " (" + t("orphan") + ")" : ""}`,
    ),
  ].join("\n");
}
$("plan").onclick = async () => {
  const text = planText();
  try {
    await navigator.clipboard.writeText(text);
    toast(t("copied"));
  } catch {
    let box = $("byhand");
    if (!box) {
      box = document.createElement("textarea");
      box.id = "byhand";
      box.readOnly = true;
      box.rows = 8;
      $("keep").append(box);
    }
    box.setAttribute("aria-label", t("plantitle"));
    box.value = text;
    box.focus();
    box.select();
    toast(t("select"));
  }
};
$("report").onclick = () => {
  const quote = (s) =>
    '"' +
    String(s)
      .replace(/^([=+@-])/, "'$1")
      .replaceAll('"', '""') +
    '"';
  const lines = [
    t("head"),
    ...rows.map((o) => [
      o.video,
      o.pdfs.join(" · "),
      o.status === "ambiguous"
        ? o.pdfs.length > 1
          ? t("many")(o.pdfs.length)
          : t("shared")
        : t(o.status),
    ]),
  ];
  const url = URL.createObjectURL(
    new Blob(
      ["\uFEFF" + lines.map((r) => r.map(quote).join(";")).join("\r\n")],
      { type: "text/csv;charset=utf-8" },
    ),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = t("file");
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
};

/* ---------- language and sound ---------- */
function speak() {
  document.documentElement.lang = lang;
  for (const el of document.querySelectorAll("[data-t]"))
    el.textContent = t(el.dataset.t);
  $("names").setAttribute("aria-label", t("names"));
  $("filter").setAttribute("aria-label", t("filter"));
  $("bar").setAttribute("aria-label", t("progress"));
  $("lang").textContent = t("other");
  $("lang").lang = lang === "fr" ? "en" : "fr";
  $("guide").href = GUIDES[lang];
  $("sound").textContent = t(sound ? "soundOn" : "soundOff");
  $("sound").setAttribute("aria-pressed", sound);
}
$("lang").onclick = () => {
  lang = lang === "fr" ? "en" : "fr";
  speak();
  draw();
};
$("sound").onclick = () => {
  sound = !sound;
  speak();
  clipSound();
};

speak();
if (typeof kept.names === "string" && kept.names.trim()) {
  $("names").value = kept.names;
  draw();
} else use(broken);
