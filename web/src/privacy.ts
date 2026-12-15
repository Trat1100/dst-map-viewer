// Privacy mode: hides world names, account folders, your user name and player ids everywhere in the UI
// (for screenshots and streaming). Turn on from the worlds menu, or open the page with ?private=1.
const KEY = "dstmv-private";
let terms: [RegExp, string][] | null = null;

export function privacyOn(): boolean {
  const q = new URLSearchParams(location.search).get("private");
  if (q === "1") return true;
  if (q === "0") return false;
  return localStorage.getItem(KEY) === "1";
}

export function setPrivacy(on: boolean) {
  localStorage.setItem(KEY, on ? "1" : "0");
  const u = new URL(location.href);
  u.searchParams.delete("private");
  location.replace(u.toString());
}

async function load() {
  if (terms) return terms;
  const r = await fetch("/api/private_terms");
  const list: [string, string][] = r.ok ? await r.json() : [];
  const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  terms = list.map(([real, alias]) => [new RegExp(esc(JSON.stringify(real).slice(1, -1)), "gi"), alias]);
  return terms;
}

/** Mask personal strings in a raw JSON response body (only when privacy mode is on). */
export async function maskText(text: string): Promise<string> {
  if (!privacyOn()) return text;
  for (const [re, alias] of await load()) text = text.replace(re, alias);
  return text;
}
