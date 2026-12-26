const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
let timer;
function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => ($("toast").hidden = true), 2800);
}
function download(name, body, mime = "application/json") {
  const a = document.createElement("a"),
    url = URL.createObjectURL(new Blob([body], { type: mime }));
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

const units = [
  "Composition",
  "Typographie",
  "Couleur",
  "Grille",
  "Illustration",
  "Projet_final",
];
const example = units.flatMap((t, i) => [
  "EPG_DESIGN_V0" + (i + 1) + "_FR.mp4",
  "EPG_DESIGN_V0" + (i + 1) + "_" + t + ".pdf",
]);
const key = (n) =>
  n
    .normalize("NFC")
    .trim()
    .replace(/\.[^.]+$/, "")
    .replace(/\s+/g, " ")
    .toLowerCase();
function ref(n, video) {
  const m = key(n).match(
    /^(epg_[a-z0-9]+(?:[_-][a-z0-9]+)*)_v(\d{1,4})(?:_(.+))?$/,
  );
  if (
    !m ||
    !+m[2] ||
    /(^|_)v\d+(_|$)/.test(m[1] + "_" + (m[3] || "")) ||
    (video && m[3] && !/^(en|fr|ar)$/.test(m[3]))
  )
    return null;
  return {
    id: m[1] + "_" + Number(m[2]),
    lang: m[3]?.match(/^(ar|fr|en)(?:_|$)/)?.[1],
  };
}
function same(a, b) {
  let x = ref(a, true),
    y = ref(b, false);
  return x && y && x.id === y.id && (!x.lang || !y.lang || x.lang === y.lang);
}
function stems(n) {
  let k = key(n),
    vs = [k];
  while (k) {
    let t = k
      .replace(
        /[ _.-]+(?:support(?:[ _.-]+de[ _.-]+cours)?|cours|document|pdf|lesson|course[ _.-]+material)$/i,
        "",
      )
      .replace(/[ _.-]+$/, "");
    if (t === k) break;
    vs.push(t);
    k = t;
  }
  return vs;
}
let data = [];
function analyze() {
  const paths = $("names")
    .value.split(/\r?\n/)
    .map((s) => s.trim().split(/[\\/]/).pop())
    .filter(Boolean);
  const vid = paths
      .filter((n) => /\.(mp4|avi|mov|webm|mkv|m4v)$/i.test(n))
      .sort((a, b) => a.localeCompare(b, "fr", { numeric: true })),
    pdf = paths.filter((n) => /\.pdf$/i.test(n));
  const vids = vid.map((v) => ({ v, list: [], ok: false })),
    unused = [];
  for (const doc of pdf) {
    const keys = stems(doc);
    let hits = vids.filter((o) => keys.includes(key(o.v)));
    if (!hits.length) hits = vids.filter((o) => same(o.v, doc));
    if (!hits.length)
      unused.push({
        v: "PDF hors module",
        p: doc,
        status: "Orphelin",
        ok: false,
      });
    for (const h of hits) h.list.push({ doc, count: hits.length });
  }
  for (const o of vids) {
    o.p = o.list.map((d) => d.doc).join(" · ");
    o.status =
      o.list.length === 0
        ? "PDF manquant"
        : o.list.length > 1 || o.list[0].count > 1
          ? "Ambigu"
          : "Validé";
    o.ok = o.status === "Validé";
  }
  data = vids.concat(unused);
  let ok = vids.filter((o) => o.ok).length;
  $("np").textContent = ok;
  $("nv").textContent = vid.length;
  $("ne").textContent = data.length - ok;
  $("bar").max = vid.length || 1;
  $("bar").value = ok;
  $("result").textContent =
    vid.length && ok === data.length
      ? "Toutes les paires sont prêtes pour le contrôle local."
      : data.length
        ? "Vérifiez les lignes signalées avant de continuer."
        : "Ajoutez une vidéo et son PDF.";
  $("report").disabled = !data.length;
  $("rows").innerHTML =
    data
      .filter((o) => $("filter").value === "all" || !o.ok)
      .map(
        (o, i) =>
          '<div class="row item"><span class="icon">' +
          String(i + 1).padStart(2, "0") +
          '</span><div class="grow"><b>' +
          esc(o.v) +
          '</b><small class="block filename"><span class="paper">PDF</span>' +
          esc(o.p || "—") +
          '</small></div><strong class="' +
          (o.ok ? "good" : "warn") +
          ' small">' +
          o.status +
          "</strong></div>",
      )
      .join("") || '<p class="small mt">Aucune ligne pour cette sélection.</p>';
}
$("names").oninput = $("filter").onchange = analyze;
function use(a) {
  $("names").value = a.join("\n");
  $("filter").value = "all";
  analyze();
}
$("files").onchange = (e) => use([...e.target.files].map((f) => f.name));
$("good").onclick = () => use(example);
$("bad").onclick = () =>
  use([
    ...example.slice(0, -1),
    "EPG_DESIGN_V01_Doublon.pdf",
    "EPG_MATH_V02_Exemple.pdf",
  ]);
$("report").onclick = () => {
  const quote = (s) =>
    '"' +
    String(s)
      .replace(/^([=+@-])/, "'$1")
      .replaceAll('"', '""') +
    '"';
  download(
    "controle.csv",
    "\uFEFF" +
      [["Vidéo", "PDF", "Statut"], ...data.map((o) => [o.v, o.p, o.status])]
        .map((r) => r.map(quote).join(";"))
        .join("\r\n"),
    "text/csv;charset=utf-8",
  );
};
$("bad").click();
