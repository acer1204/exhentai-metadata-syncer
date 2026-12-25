import axios from "axios";

export const api = axios.create({ baseURL: "/api" });

/** Canonical detail schema — 與 comic-metadata-syncer 完全相同。 */
export interface SourceDetail {
  source: string;
  id: string;
  url: string;
  match_score: number;
  title_cn: string;
  title_native: string;
  summary: string;
  serialization_start_date: string;
  first_volume_date: string;
  cover: string;
  platform: string;
  authors: string[];
  artists: string[];
  publisher: string;
  magazine: string;
  isbn: string;
  alt_titles: string[];
  volumes: string;
  chapters: string;
  status: string;
  tags: string[];
  rating: { score: number | null; rank: number | null; total: number | null };
  infobox: Record<string, any>;
}

export interface MetadataResult {
  query: string;
  sources: SourceDetail[];
}

export interface SourceStatus {
  name: string;
  enabled: boolean;
  ready: boolean;
  requires_key: boolean;
  nfo_crawl: boolean;
}

export interface SettingsOut {
  enabled_sources: string[];
  exhentai_cookie_set: boolean;
  fuzz_threshold: number;
  search_languages: string[];     // [] = 不限
  available_languages: string[];
  built_in_exclusions: boolean;
  built_in_excluded_tags: string[];
  extra_excluded_tags: string[];
}

export interface SettingsPatch {
  enabled_sources?: string[];
  exhentai_cookie?: string;   // omit field to leave unchanged; "" to clear
  fuzz_threshold?: number;
  search_languages?: string[];
  built_in_exclusions?: boolean;
  extra_excluded_tags?: string[];
}

export const LANGUAGE_LABELS: Record<string, string> = {
  japanese: "日文", chinese: "中文", english: "英文", korean: "韓文", dutch: "荷蘭文", french: "法文",
  german: "德文", hungarian: "匈牙利文", italian: "義大利文", polish: "波蘭文", portuguese: "葡萄牙文",
  russian: "俄文", spanish: "西班牙文", thai: "泰文", vietnamese: "越南文", other: "其他",
};

/** FastAPI 的 detail 可能是字串，也可能是 422 的錯誤陣列 */
export function errorText(e: any): string {
  const detail = e?.response?.data?.detail;
  if (Array.isArray(detail)) return detail.map(d => d.msg).join("; ");
  return detail ?? e?.message ?? "發生未知錯誤";
}

export const Api = {
  version: () => api.get<{ name: string; version: string }>("/version").then(r => r.data),
  sources: () => api.get<SourceStatus[]>("/sources").then(r => r.data),
  checkSource: (name: string) =>
    api.get<{ ok: boolean; message: string }>(`/sources/${name}/check`).then(r => r.data),
  checkCookie: (exhentai_cookie: string) =>
    api.post<{ ok: boolean; message: string }>("/sources/exhentai/check", { exhentai_cookie }).then(r => r.data),
  metadata: (q: string, page = 1) =>
    api.get<MetadataResult>("/metadata", { params: { q, page, limit: 100 } }).then(r => r.data),
  exportZip: (source: string, id: string) =>
    api.get<Blob>("/export.zip", { params: { source, id }, responseType: "blob" }).then(r => r.data),
  getSettings: () => api.get<SettingsOut>("/settings").then(r => r.data),
  updateSettings: (patch: SettingsPatch) =>
    api.put<SettingsOut>("/settings", patch).then(r => r.data),
};
