import { useEffect, useState } from "react";
import { Api, MetadataResult, SourceDetail, errorText } from "../lib/api";

const ACCENT: Record<string, string> = {
  ehentai: "#c9a227",
  exhentai: "#8b5cf6",
};

export default function Lookup() {
  const [q, setQ] = useState("");
  const [result, setResult] = useState<MetadataResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function search(term = q.trim()) {
    if (!term || loading) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      setResult(await Api.metadata(term));
    } catch (e: any) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }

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
      </div>

      {error && (
        <div style={{ background: "#3d1a1d", border: "1px solid #a40e26", padding: 12, borderRadius: 6, marginBottom: 16 }}>
          ❌ {error}
        </div>
      )}

      {result && <Results sources={result.sources} />}

      {!result && !loading && !error && (
        <div style={{ color: "#6e7681", textAlign: "center", marginTop: 80 }}>
          輸入關鍵字後按 Enter
        </div>
      )}
    </div>
  );
}

/** 兩站常有同一部作品,相同 id 合併成一張卡片。 */
function Results({ sources }: { sources: SourceDetail[] }) {
  const byId = new Map<string, SourceDetail[]>();
  for (const d of sources) if (d.id) byId.set(d.id, [...(byId.get(d.id) ?? []), d]);

  const names = [...new Set(sources.map(d => d.source))].sort();
  return (
    <>
      <div style={{ display: "flex", flexDirection: "column", gap: 4, marginBottom: 16, fontSize: 13 }}>
        {names.map(name => {
          const mine = sources.filter(d => d.source === name);
          const { error, excluded_in_search: hidden } = mine[0].infobox;
          const count = mine.filter(d => d.id).length;
          return (
            <div key={name} style={{ color: error ? "#d29922" : "#8b949e" }}>
              <b style={{ color: ACCENT[name] }}>{name.toUpperCase()}</b>{" "}
              {error ?? (count ? `${count} 筆` : "沒有可顯示的結果")}
              {hidden && `,另有 ${hidden} 筆帶有排除標籤,不列出`}
              {hidden && <>(<a href="#settings">查看排除清單</a>)</>}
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
