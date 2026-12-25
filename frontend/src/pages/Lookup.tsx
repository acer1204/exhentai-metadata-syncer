import { useEffect, useState } from "react";
import { Api, LANGUAGE_LABELS, SourceDetail, errorText } from "../lib/api";

const ACCENT: Record<string, string> = {
  ehentai: "#c9a227",
  exhentai: "#8b5cf6",
};

export default function Lookup() {
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  const [pages, setPages] = useState<SourceDetail[][]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [languages, setLanguages] = useState<string[]>([]);

  async function load(text: string, previous: SourceDetail[][]) {
    if (!text || loading) return;
    setLoading(true);
    setError("");
    setTerm(text);
    setPages(previous);
    try {
      const r = await Api.metadata(text, previous.length + 1);
      setPages([...previous, r.sources]);
    } catch (e: any) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }

  const search = (text = q.trim()) => load(text, []);
  const hasMore = pages.at(-1)?.some(d => d.infobox.has_more) ?? false;

  useEffect(() => {
    Api.getSettings().then(s => setLanguages(s.search_languages)).catch(() => {});
  }, []);

  // 支援 ?q= 深連結：開頁自動帶入並查詢
  useEffect(() => {
    const initial = new URLSearchParams(window.location.search).get("q");
    if (initial) {
      setQ(initial);
      search(initial);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto", padding: "32px 24px" }}>
      <header style={{ marginBottom: 32, display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 28 }}>📖 Gallery Metadata 查詢</h1>
          <p style={{ color: "#8b949e", marginTop: 6 }}>
            同時查 E-Hentai 與 ExHentai，schema 與漫畫版相同
          </p>
        </div>
        <nav style={{ fontSize: 15, paddingTop: 6, whiteSpace: "nowrap" }}>
          <a href="#settings">⚙️ 設定</a>
        </nav>
      </header>

      <div style={{ display: "flex", gap: 10, marginBottom: 8 }}>
        <input
          autoFocus
          value={q}
          onChange={e => setQ(e.target.value)}
          onKeyDown={e => e.key === "Enter" && !e.nativeEvent.isComposing && search()}
          placeholder="中、日、韓、英文標題,或直接貼 gallery 網址"
          style={{ flex: 1, minWidth: 0, fontSize: 16, padding: "10px 14px" }}
        />
        <button onClick={() => search()} disabled={loading} style={{ fontSize: 15, padding: "10px 22px" }}>
          {loading ? "查詢中…" : "查詢"}
        </button>
      </div>
      <div style={{ color: "#6e7681", fontSize: 12, marginBottom: 24 }}>
        可加站方標籤語法縮小範圍,例如 <code>language:chinese</code>、<code>artist:"name$"</code>
        {languages.length > 0 && (
          <div style={{ marginTop: 4 }}>
            只搜尋:{languages.map(l => LANGUAGE_LABELS[l] ?? l).join("、")}(<a href="#settings">變更</a>)
          </div>
        )}
      </div>

      {error && (
        <div style={{ background: "#3d1a1d", border: "1px solid #a40e26", padding: 12, borderRadius: 6, marginBottom: 16 }}>
          ❌ {error}
        </div>
      )}

      {pages.length > 0 && <Results pages={pages} />}

      {hasMore && (
        <div style={{ textAlign: "center", marginTop: 24 }}>
          <button onClick={() => load(term, pages)} disabled={loading} style={{ background: "#30363d", padding: "10px 28px" }}>
            {loading ? "載入中…" : "載入更多"}
          </button>
        </div>
      )}

      {pages.length === 0 && !loading && !error && (
        <div style={{ color: "#6e7681", textAlign: "center", marginTop: 80 }}>
          輸入關鍵字後按 Enter
        </div>
      )}
    </div>
  );
}

/** 兩站常有同一部作品,相同 id 合併成一張卡片。 */
function Results({ pages }: { pages: SourceDetail[][] }) {
  const sources = pages.flat();
  const byId = new Map<string, SourceDetail[]>();
  for (const d of sources) {
    const same = byId.get(d.id) ?? [];
    if (d.id && !same.some(x => x.source === d.source)) byId.set(d.id, [...same, d]);
  }

  const names = [...new Set(sources.map(d => d.source))].sort();
  return (
    <>
      <div style={{ display: "flex", flexDirection: "column", gap: 4, marginBottom: 16, fontSize: 13 }}>
        {names.map(name => {
          const mine = sources.filter(d => d.source === name);
          const firsts = pages.map(p => p.find(d => d.source === name)?.infobox ?? {});
          const error = firsts.find(i => i.error)?.error;
          const hidden = firsts.reduce((n, i) => n + (i.excluded_in_search ?? 0), 0);
          const count = new Set(mine.filter(d => d.id).map(d => d.id)).size;
          return (
            <div key={name} style={{ color: error ? "#d29922" : "#8b949e" }}>
              <b style={{ color: ACCENT[name] }}>{name.toUpperCase()}</b>{" "}
              {error ?? (count ? `${count} 筆` : "沒有可顯示的結果")}
              {hidden > 0 && `,另有 ${hidden} 筆帶有排除標籤,不列出`}
              {hidden > 0 && <>(<a href="#settings">查看排除清單</a>)</>}
            </div>
          );
        })}
      </div>
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fill, minmax(min(380px, 100%), 1fr))",
        gap: 20,
      }}>
        {[...byId.values()].map(ds => <GalleryCard key={ds[0].id} ds={ds} />)}
      </div>
    </>
  );
}

function GalleryCard({ ds }: { ds: SourceDetail[] }) {
  const d = ds[0];
  const accent = ACCENT[d.source] ?? "#8b949e";
  const info = d.infobox;
  const primary = d.title_cn || d.title_native;
  const others = [d.title_native, ...d.alt_titles].filter(t => t && t !== primary);
  const list = (v?: string[]) => (v ?? []).join("、");
  const [exporting, setExporting] = useState(false);
  const [exportMsg, setExportMsg] = useState("");

  async function doExport() {
    setExporting(true);
    setExportMsg("");
    try {
      const url = URL.createObjectURL(await Api.exportZip(d.source, d.id));
      const a = document.createElement("a");
      a.href = url;
      a.download = `${primary.replace(/[\\/:*?"<>|]/g, " ").trim().slice(0, 80) || d.id}.zip`;
      a.click();
      URL.revokeObjectURL(url);
      setExportMsg("✅ 已下載");
    } catch (e: any) {
      const blob = e?.response?.data;
      const detail = blob instanceof Blob ? JSON.parse(await blob.text().catch(() => "{}")).detail : null;
      setExportMsg("❌ " + (detail ?? errorText(e)));
    } finally {
      setExporting(false);
    }
  }

  return (
    <div style={{
      background: "#161b22", border: "1px solid #21262d", borderRadius: 10,
      borderTop: `4px solid ${accent}`, padding: 18, overflow: "hidden",
    }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 14, gap: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ fontWeight: 700 }}>{d.platform}</span>
          <span title="模糊比對分數" style={{
            background: "#21262d", color: scoreColor(d.match_score),
            padding: "2px 8px", borderRadius: 10, fontSize: 12, fontWeight: 600,
          }}>
            {d.match_score.toFixed(1)}
          </span>
        </div>
        <div style={{ display: "flex", gap: 12, fontSize: 13, flexShrink: 0 }}>
          <a href={`/api/metadata/${d.source}/${d.id}`} target="_blank" rel="noreferrer">JSON</a>
          {ds.map(x => (
            <a key={x.source} href={x.url} target="_blank" rel="noreferrer">{x.source}</a>
          ))}
        </div>
      </div>

      <div style={{ display: "flex", gap: 16, marginBottom: 16 }}>
        {d.cover && (
          <img src={d.cover} referrerPolicy="no-referrer" loading="lazy" alt=""
               style={{ width: 120, height: 170, objectFit: "cover", borderRadius: 6, flexShrink: 0 }} />
        )}
        <div style={{ minWidth: 0 }}>
          <div style={{ fontSize: 17, fontWeight: 700, lineHeight: 1.4, wordBreak: "break-word" }}>
            {primary || "(無標題)"}
          </div>
          {others.map(t => (
            <div key={t} style={{ fontSize: 13, color: "#8b949e", marginTop: 4, wordBreak: "break-word" }}>{t}</div>
          ))}
          <div style={{ marginTop: 10, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <button onClick={doExport} disabled={exporting} style={{ fontSize: 13, padding: "6px 12px" }}>
              {exporting ? "打包中…" : "📦 下載 ComicInfo + 封面 (ZIP)"}
            </button>
            {exportMsg && <span style={{ fontSize: 12, color: "#8b949e" }}>{exportMsg}</span>}
          </div>
        </div>
      </div>

      <Row label="作者" value={list(d.authors)} />
      <Row label="社團" value={d.publisher} />
      <Row label="原作" value={list(info.parodies)} />
      <Row label="角色" value={list(info.characters)} />
      <Row label="語言" value={list(info.languages)} />
      <Row label="頁數" value={info.pages ? `${info.pages} 頁` : ""} />
      <Row label="上傳日期" value={info.posted} />
      <Row label="評分" value={d.rating.score != null ? `${d.rating.score} / 10` : ""} />

      <div style={{ marginTop: 14, paddingTop: 14, borderTop: "1px solid #21262d" }}>
        <div style={{ color: "#8b949e", fontSize: 13, marginBottom: 8 }}>標籤</div>
        {d.tags.length > 0 ? (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {d.tags.map(t => (
              <span key={t} style={{
                background: "#21262d", color: "#c9d1d9", padding: "3px 9px",
                borderRadius: 12, fontSize: 12,
              }}>{t}</span>
            ))}
          </div>
        ) : (
          <span style={{ color: "#6e7681" }}>—</span>
        )}
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string | null | undefined }) {
  const empty = !value;
  return (
    <div style={{ display: "flex", gap: 12, padding: "6px 0", fontSize: 14 }}>
      <span style={{ color: "#8b949e", width: 70, flexShrink: 0 }}>{label}</span>
      <span style={{ color: empty ? "#6e7681" : "#e6edf3", wordBreak: "break-word" }}>{empty ? "—" : value}</span>
    </div>
  );
}

function scoreColor(s: number): string {
  if (s >= 90) return "#3fb950";
  if (s >= 75) return "#d29922";
  return "#f85149";
}
