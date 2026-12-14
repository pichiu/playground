// 從上游 seat-lookup 抓每一幕的全場地標（位置＋核心色＋外環色），寫成 seat-journey 用的 landmarks.json。
// 用 dome-app 自己的解析器（src/import/flowBundle.ts），座標正規化與匯入完全同一套。
//
// 在 tzuchi-dome-app 的 checkout 裡、能連到上游的機器上跑：
//   cd tzuchi-dome-app
//   pnpm exec tsx <playground>/design-explorations/taipei-dome/flow/seat-journey/build/dump-landmarks.ts > landmarks.json
// 再把 landmarks.json 放到 seat-journey/build/，重跑 build.py。
// 離線：加 `--file <存下來的 seat_lookup.html>`（外部 data/*.js 會先找 HTML 同目錄）。
import { readFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";

const URL_DEFAULT = "https://seat-lookup.qori.workers.dev/seat_lookup";
const arg = (n: string) => { const i = process.argv.indexOf(n); return i >= 0 ? process.argv[i + 1] : undefined; };

async function main() {
  const app = resolve(process.env.DOME_APP ?? process.cwd());
  const fb = await import(join(app, "src/import/flowBundle.ts"));
  const file = arg("--file"), url = arg("--url") ?? URL_DEFAULT;
  const get = async (u: string) => { const r = await fetch(u); if (!r.ok) throw new Error(`${r.status} ${u}`); return r.text(); };
  const html = file ? await readFile(file, "utf8") : await get(url);
  const raw = JSON.parse(fb.extractBundleText(html));
  const entries = await Promise.all(fb.dataFileRefsFromManifest(raw).map(async ({ key, path }: { key: string; path: string }) => {
    let text: string;
    if (file) { try { text = await readFile(join(dirname(file), path), "utf8"); } catch { text = await get(new URL(path, new URL(url)).toString()); } }
    else text = await get(new URL(path, new URL(url)).toString());
    const p = fb.parseDataFile(text); if (p.key !== key) throw new Error(`key 不符 ${key} ≠ ${p.key}`); return p;
  }));
  const bundle = fb.buildBundle(raw, entries);
  const r4 = (v: number) => Math.round(v * 1e4) / 1e4;
  const scenes: Record<string, { name: string; marks: (string | number | null)[][] }> = {};
  for (const code of Object.keys(bundle.scenes)) {
    scenes[code] = {
      name: bundle.scenes[code].name,
      // [markId, side, fx, fy, core, ring]；fx/fy 與 dome-app 同空間（舞台圓 r=1）
      marks: fb.normalizeScene(bundle, code).map((m: { markId: string; side: string; fx: number; fy: number; core: string | null; ring: string | null }) =>
        [m.markId, m.side, r4(m.fx), r4(m.fy), m.core, m.ring]),
    };
  }
  process.stdout.write(JSON.stringify({ source: file ?? url, m_per_unit: bundle.m_per_unit, scenes }));
}
main().catch((e) => { console.error(e); process.exit(1); });
