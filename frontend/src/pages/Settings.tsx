import { useEffect, useState } from "react";
import { Api, LANGUAGE_LABELS, SettingsOut, SettingsPatch, SourceStatus, errorText } from "../lib/api";

const tagStyle = { background: "#21262d", padding: "3px 10px", borderRadius: 12, fontSize: 12 };
const EMPTY_COOKIE = { ipb_member_id: "", ipb_pass_hash: "", igneous: "" };

export default function Settings() {
  const [eff, setEff] = useState<SettingsOut | null>(null);
  const [sources, setSources] = useState<SourceStatus[]>([]);
  const [enabled, setEnabled] = useState<string[]>([]);
  const [cookie, setCookie] = useState(EMPTY_COOKIE);
  const [fuzz, setFuzz] = useState(75);
  const [langs, setLangs] = useState<string[]>([]);
  const [builtIn, setBuiltIn] = useState(true);
  const [tags, setTags] = useState<string[]>([]);
  const [newTag, setNewTag] = useState("");
  const [version, setVersion] = useState("");
  const [check, setCheck] = useState<{ ok: boolean; message: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  async function reload() {
    setMsg(""); setCheck(null);
    const s = await Api.getSettings();
    setEff(s);
    setEnabled(s.enabled_sources);
    setFuzz(s.fuzz_threshold);
    setLangs(s.search_languages.length ? s.search_languages : s.available_languages);
    setBuiltIn(s.built_in_exclusions);
    setTags(s.extra_excluded_tags);
    setNewTag("");
    setCookie(EMPTY_COOKIE);
    setSources(await Api.sources());
  }
  useEffect(() => {
    reload().catch(() => setMsg("無法讀取目前設定"));
    Api.version().then(v => setVersion(v.version)).catch(() => {});
  }, []);

  async function put(patch: SettingsPatch, done: string) {
    setBusy(true); setMsg(""); setCheck(null);
    try {
      const updated = await Api.updateSettings(patch);
      setEff(updated);
      if (patch.enabled_sources) setEnabled(updated.enabled_sources);
      if (patch.extra_excluded_tags) { setTags(updated.extra_excluded_tags); setNewTag(""); }
      setCookie(EMPTY_COOKIE);
      setSources(await Api.sources());
      setMsg(done);
    } catch (e: any) {
      setMsg("❌ 儲存失敗:" + errorText(e));
    } finally {
      setBusy(false);
    }
  }

  function withNewTag() {
    const added = newTag.split(/[,，、]/).map(t => t.trim().toLowerCase()).filter(Boolean);
    return [...new Set([...tags, ...added])];
  }

  const cookieText = Object.entries(cookie)
    .filter(([, v]) => v.trim())
    .map(([k, v]) => `${k}=${v.trim()}`)
    .join("; ");

  function save() {
    if (langs.length === 0) { setMsg("❌ 搜尋語言至少要選一種"); return; }
    const patch: SettingsPatch = {
      enabled_sources: enabled,
      fuzz_threshold: fuzz,
      search_languages: langs,
      built_in_exclusions: builtIn,
      extra_excluded_tags: withNewTag(),
    };
    if (cookieText) patch.exhentai_cookie = cookieText;
    return put(patch, "✅ 已儲存,新設定立即生效");
  }

  async function testLogin() {
    setBusy(true); setCheck(null); setMsg("");
    try {
      if (cookieText) {
        const r = await Api.checkCookie(cookieText);
        setCheck(r.ok ? { ok: true, message: `${r.message}。尚未儲存,請按「儲存 cookie」` } : r);
      } else {
        setCheck(await Api.checkSource("exhentai"));
      }
    } catch (e: any) {
      setCheck({ ok: false, message: errorText(e) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ maxWidth: 720, margin: "0 auto", padding: "32px 24px" }}>
      <header style={{ marginBottom: 24, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 24 }}>
            ⚙️ 設定 <span style={{ fontSize: 13, fontWeight: 400, color: "#8b949e" }}>{version}</span>
          </h1>
          <p style={{ color: "#8b949e", marginTop: 4 }}>
            修改後寫進 <code>data/settings.json</code>,重啟也不會掉
          </p>
        </div>
        <a href="#" style={{ fontSize: 14 }}>← 返回查詢</a>
      </header>

      <Section title="來源">
        <Field label="啟用的 metadata 來源" hint="停用的來源不參與搜尋(source=all 會跳過,指名查詢會回錯誤);立即生效">
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {sources.map(s => (
              <label key={s.name} style={{
                display: "flex", alignItems: "center", gap: 10,
                background: "#0d1117", border: "1px solid #30363d", borderRadius: 6,
                padding: "8px 10px", cursor: "pointer",
              }}>
                <input
                  type="checkbox"
                  checked={enabled.includes(s.name)}
                  onChange={e => setEnabled(
                    e.target.checked
                      ? [...enabled, s.name]
                      : enabled.filter(n => n !== s.name)
                  )}
                />
                <span style={{ fontWeight: 600, width: 110 }}>{s.name}</span>
                <span style={{ fontSize: 12, color: s.ready ? "#3fb950" : "#d29922" }}>
                  {s.ready ? "✓ 已就緒" : "⚠ 尚未設定 cookie"}
                </span>
              </label>
            ))}
          </div>
        </Field>
      </Section>

      <Section title="ExHentai 登入">
        <Field
          label="Cookie"
          hint={eff?.exhentai_cookie_set
            ? "目前已設定,要更換才貼;內容不會再顯示出來"
            : "尚未設定。未設定時 ExHentai 不會查詢,E-Hentai 不受影響"}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {(Object.keys(EMPTY_COOKIE) as (keyof typeof EMPTY_COOKIE)[]).map(k => (
              <label key={k} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <code style={{ width: 120, flexShrink: 0, fontSize: 13, color: "#8b949e" }}>{k}</code>
                <input
                  type="password"
                  autoComplete="off"
                  value={cookie[k]}
                  onChange={e => { setCookie({ ...cookie, [k]: e.target.value }); setCheck(null); }}
                  style={{ flex: 1, minWidth: 0 }}
                />
              </label>
            ))}
          </div>
        </Field>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <button onClick={testLogin} disabled={busy || (!eff?.exhentai_cookie_set && !cookieText)}
                  style={{ background: "#1f6feb", fontSize: 13 }}>
            {busy ? "處理中…" : "測試登入"}
          </button>
          {cookieText && (
            <button onClick={() => put({ exhentai_cookie: cookieText }, "✅ cookie 已儲存")}
                    disabled={busy} style={{ fontSize: 13 }}>
              儲存 cookie
            </button>
          )}
          {eff?.exhentai_cookie_set && (
            <button onClick={() => put({ exhentai_cookie: "" }, "✅ 已清除 cookie")} disabled={busy}
                    style={{ background: "#a40e26", fontSize: 13 }}>
              清除 cookie
            </button>
          )}
          {check ? (
            <span style={{ fontSize: 13, color: check.ok ? "#3fb950" : "#f85149" }}>
              {check.ok ? "✓ " : "✗ "}{check.message}
            </span>
          ) : msg && <span style={{ fontSize: 13, color: "#8b949e" }}>{msg}</span>}
        </div>
        <ol style={{ color: "#8b949e", fontSize: 13, lineHeight: 1.8, paddingLeft: 20, margin: "14px 0 0" }}>
          <li>用自己的瀏覽器登入 <a href="https://forums.e-hentai.org/" target="_blank" rel="noreferrer">forums.e-hentai.org</a></li>
          <li>開啟 <a href="https://exhentai.org/" target="_blank" rel="noreferrer">exhentai.org</a>,確認看得到內容</li>
          <li>按 F12 → Application(Firefox 為「儲存空間」)→ Cookies → https://exhentai.org,把同名的三個值分別貼到上面</li>
        </ol>
      </Section>

      <Section title="搜尋語言">
        <Field label="只顯示勾選的語言" hint="全部勾選等於不限。站方不分繁體與簡體;沒有標示語言的作品視為日文。E-Hentai 帳號裡的語言設定不會套用到這裡">
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(110px, 1fr))", gap: 8 }}>
            {eff?.available_languages.map(l => (
              <label key={l} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 14, cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={langs.includes(l)}
                  onChange={e => setLangs(e.target.checked ? [...langs, l] : langs.filter(x => x !== l))}
                />
                {LANGUAGE_LABELS[l] ?? l}
              </label>
            ))}
          </div>
          <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
            <button onClick={() => setLangs(eff?.available_languages ?? [])} style={{ background: "#30363d", fontSize: 13 }}>全選</button>
            <button onClick={() => setLangs([])} style={{ background: "#30363d", fontSize: 13 }}>全不選</button>
          </div>
        </Field>
      </Section>

      <Section title="排除標籤">
        <Field label="內建規則（涉及未成年角色）" hint="關閉後這些標籤不再過濾作品；只保留下面的自訂清單">
          <label style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer" }}>
            <input type="checkbox" checked={builtIn} onChange={e => setBuiltIn(e.target.checked)} />
            <span style={{ fontSize: 14 }}>{builtIn ? "套用內建排除規則" : "不套用（全部列出）"}</span>
          </label>
          {builtIn && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 8 }}>
              {eff?.built_in_excluded_tags.map(t => (
                <span key={t} style={{ ...tagStyle, color: "#8b949e" }}>🔒 {t}</span>
              ))}
            </div>
          )}
        </Field>
        <Field label="自訂" hint="加入不想看到的標籤,例如 guro 或 female:netorare(帶前綴時只比對該類別)。加入後請按「儲存設定」">
          {tags.length > 0 && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 8 }}>
              {tags.map(t => (
                <span key={t} style={{ ...tagStyle, color: "#c9d1d9" }}>
                  {t}
                  <button onClick={() => setTags(tags.filter(x => x !== t))} aria-label={`移除 ${t}`}
                          style={{ background: "none", color: "#f85149", padding: "0 0 0 8px", fontSize: 13 }}>
                    ✕
                  </button>
                </span>
              ))}
            </div>
          )}
          <div style={{ display: "flex", gap: 8 }}>
            <input
              value={newTag}
              onChange={e => setNewTag(e.target.value)}
              onKeyDown={e => {
                if (e.key === "Enter" && !e.nativeEvent.isComposing) { setTags(withNewTag()); setNewTag(""); }
              }}
              placeholder="輸入標籤後按 Enter,可用逗號分隔多個"
              style={{ flex: 1, minWidth: 0 }}
            />
            <button onClick={() => { setTags(withNewTag()); setNewTag(""); }} disabled={!newTag.trim()}
                    style={{ background: "#30363d", fontSize: 13 }}>
              加入
            </button>
          </div>
        </Field>
      </Section>

      <Section title="匹配">
        <Field label="Fuzz 閾值 (0-100)" hint="模糊匹配的最低分數;不強制套用,給客戶端參考">
          <input
            type="number" min={0} max={100}
            value={fuzz}
            onChange={e => setFuzz(Math.min(100, Math.max(0, Math.round(Number(e.target.value)))))}
            style={{ width: 120 }}
          />
        </Field>
      </Section>

      <div style={{ marginTop: 24, display: "flex", gap: 10, alignItems: "center" }}>
        <button onClick={save} disabled={busy}>{busy ? "儲存中…" : "儲存設定"}</button>
        <button onClick={reload} disabled={busy} style={{ background: "#30363d" }}>還原成目前值</button>
        {msg && <span style={{ color: "#8b949e" }}>{msg}</span>}
      </div>

      {eff && (
        <div style={{ marginTop: 32, padding: 16, background: "#161b22", border: "1px solid #21262d", borderRadius: 8 }}>
          <div style={{ color: "#8b949e", fontSize: 13, marginBottom: 8 }}>目前生效</div>
          <pre style={{ margin: 0, color: "#c9d1d9", fontSize: 12, whiteSpace: "pre-wrap" }}>
{JSON.stringify(eff, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div style={{ marginTop: 20 }}>
      <h3 style={{ margin: "0 0 12px", fontSize: 15, color: "#c9d1d9" }}>{title}</h3>
      <div style={{ padding: 16, background: "#161b22", border: "1px solid #21262d", borderRadius: 8 }}>
        {children}
      </div>
    </div>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div style={{ marginBottom: 14 }}>
      <div style={{ fontSize: 13, color: "#c9d1d9", marginBottom: 4 }}>{label}</div>
      {children}
      {hint && <div style={{ fontSize: 12, color: "#6e7681", marginTop: 4 }}>{hint}</div>}
    </div>
  );
}
