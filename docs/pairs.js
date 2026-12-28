// The pairing rule, on names only. It follows the same idea as the check
// in the Windows app: a shared name or a full code makes a pair, order never does.
export const VIDEO = /\.(mp4|avi|mov|webm|mkv|m4v)$/i;
export const PDF = /\.pdf$/i;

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
  const x = ref(a, true);
  const y = ref(b, false);
  return x && y && x.id === y.id && (!x.lang || !y.lang || x.lang === y.lang);
}
function stems(n) {
  let k = key(n);
  const list = [k];
  while (k) {
    const t = k
      .replace(
        /[ _.-]+(?:support(?:[ _.-]+de[ _.-]+cours)?|cours|document|pdf|lesson|course[ _.-]+material)$/i,
        "",
      )
      .replace(/[ _.-]+$/, "");
    if (t === k) break;
    list.push(t);
    k = t;
  }
  return list;
}

export const parse = (text) =>
  text
    .split(/\r?\n/)
    .map((s) => s.trim().split(/[\\/]/).pop())
    .filter(Boolean);

// status: ok, missing, ambiguous (video rows) or orphan (a PDF without a video)
export function pair(names) {
  const pdf = names.filter((n) => PDF.test(n));
  const lessons = names
    .filter((n) => VIDEO.test(n))
    .sort((a, b) => a.localeCompare(b, "fr", { numeric: true }))
    .map((video) => ({ video, pdfs: [], shared: false }));
  const orphans = [];
  for (const doc of pdf) {
    const keys = stems(doc);
    let hits = lessons.filter((o) => keys.includes(key(o.video)));
    if (!hits.length) hits = lessons.filter((o) => same(o.video, doc));
    if (!hits.length)
      orphans.push({ video: "", pdfs: [doc], status: "orphan" });
    for (const h of hits) {
      h.pdfs.push(doc);
      if (hits.length > 1) h.shared = true;
    }
  }
  for (const o of lessons)
    o.status = !o.pdfs.length
      ? "missing"
      : o.pdfs.length > 1 || o.shared
        ? "ambiguous"
        : "ok";
  return [...lessons, ...orphans];
}
// The name that would complete a video. "EPG_DESIGN_V06_FR.mp4" expects "EPG_DESIGN_V06_FR.pdf".
export const expected = (video) => video.replace(/\.[^.]+$/, "") + ".pdf";
