# ExHentai Metadata Syncer

E-Hentai / ExHentai gallery metadata 服務：同時查詢兩站，以**統一 canonical JSON** 提供 REST API 與 MCP server，附深色主題網頁介面。

本專案與姊妹作使用相同的架構與 API 形狀，client 可以用同一套整合程式碼接四個服務：

| 專案 | 領域 | 來源 |
|---|---|---|
| [comic-metadata-syncer](https://github.com/acer1204/comic-metadata-syncer) | 漫畫 | Bangumi、AniList |
| [show-metadata-syncer](https://github.com/acer1204/show-metadata-syncer) | 電視節目 / 電影 | TheTVDB、TMDB |
| [jav-metadata-syncer](https://github.com/acer1204/jav-metadata-syncer) | 成人影片 | JavBus、JavTrailers、MissAV |
| **exhentai-metadata-syncer**（本專案） | 同人誌 / 畫廊 | E-Hentai、ExHentai |

## 預覽

| 查詢 | 設定 | API 文件（/docs） |
|---|---|---|
| ![search](preview/01-search.png) | ![settings](preview/02-settings.png) | ![docs](preview/03-docs.png) |

## 特色

- **雙來源**：`ehentai` 免登入即可使用；`exhentai` 填入登入 cookie 後啟用
- **schema 與 comic 版完全相同**：同樣的 23 個欄位，已接 comic 的 client 換 base URL 與來源名即可
- **不依賴網頁版面**：搜尋頁只用來取得 gallery id，完整資料一律走官方 JSON API
- **登入失效有明確訊息**：ExHentai 未登入時只會回傳空白頁，本服務會轉成清楚的錯誤原因
- **先測試再儲存**：設定頁可以先驗證 cookie，成功後才寫入
- **多語標題搜尋**：中（繁簡互通）、日、韓、英文皆可，也可以直接貼上整串標題
- **支援站方標籤語法**：`language:chinese`、`artist:"name$"`，也可以直接貼 gallery 網址
- **REST API + MCP server**：同一份資料同時供程式與 agent 使用

## 專案結構

```
backend/
  app/
    main.py              # FastAPI 入口（CORS / charset / MCP / 靜態前端）
    config.py            # env 設定 (pydantic-settings)
    runtime_settings.py  # UI 設定持久化 (data/settings.json)
    api/
      common.py          #   來源與 cookie 解析、錯誤對應
      preview.py         #   GET /api/preview
      metadata.py        #   GET /api/metadata
      sources.py         #   GET /api/sources、連線測試
      settings.py        #   GET/PUT /api/settings
    sources/
      base.py            # canonical schema 與欄位轉換
      __init__.py        # SOURCES registry
    clients/
      eh.py              # E-Hentai / ExHentai client（搜尋、gdata API、限速、快取）
      query.py           # 搜尋字串處理（繁簡展開、退階搜尋）
frontend/                # React + Vite（查詢 / 設定）
.env.example             # 設定範本
```

## 快速開始

### Docker（建議）

```bash
cp .env.example .env
docker compose up -d --build
```

開 http://localhost:7713 。`./data` 是設定持久化目錄。沒有 `.env` 也能啟動，會使用內建預設值。

### 本機開發

```bash
# 後端 (port 7713)
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 7713 --reload

# 前端 (port 5176，/api 自動 proxy 到 7713)
cd frontend
npm install
npm run dev
```

## 設定（.env）

| 變數 | 預設 | 說明 |
|---|---|---|
| `ENABLED_SOURCES` | `ehentai,exhentai` | 啟用的來源 |
| `IPB_MEMBER_ID`、`IPB_PASS_HASH`、`IGNEOUS` | 空 | ExHentai 登入 cookie，也可以改在設定頁填寫 |
| `EXTRA_EXCLUDED_TAGS` | 空 | 自訂的排除標籤，逗號分隔 |
| `FUZZ_THRESHOLD` | `75` | 模糊比對參考門檻，不強制過濾 |
| `REQUEST_INTERVAL` | `1.0` | 對外請求的最小間隔秒數 |
| `CORS_ORIGINS` | `*` | 允許的來源網域 |

優先序：設定頁儲存的值（`data/settings.json`）> `.env` > 內建預設值。修改 `.env` 後執行 `docker compose up -d` 套用。

在設定頁按「清除 cookie」也算一次儲存，會讓 `.env` 裡的 cookie 失效，直到在設定頁重新填寫，或刪除 `data/settings.json` 裡的對應欄位。

## ExHentai 登入設定

ExHentai 未登入時不會顯示任何內容（轉址到論壇或回傳空白頁）。本服務不經手帳號密碼，改用瀏覽器登入後的 cookie：

1. 用自己的瀏覽器登入 https://forums.e-hentai.org/
2. 開啟 https://exhentai.org/ ，確認看得到內容
3. F12 → Application（Firefox 為「儲存空間」）→ Cookies → `https://exhentai.org`，找到 `ipb_member_id`、`ipb_pass_hash`、`igneous`
4. 把三個值分別貼到**設定頁 → ExHentai 登入**，按「測試登入」（此時不會寫入），確認成功後按「儲存 cookie」

> **cookie 等同登入憑證，請勿外流。** 它以明文存在 `data/settings.json` 或 `.env`（兩者都已列入 `.gitignore`），API 只會回報是否已設定、不會回傳內容，也只會送往 exhentai.org。本服務沒有存取驗證，請勿直接對外網開放。

## API

互動式文件：http://localhost:7713/docs

| Method | Path | 說明 |
|---|---|---|
| GET | `/api/health` | 健康檢查 |
| GET | `/api/version` | 目前執行的版本 |
| GET | `/api/sources` | 來源清單與狀態 |
| GET | `/api/sources/{name}/check` | 實際連線測試（確認已儲存的 cookie 是否仍有效） |
| POST | `/api/sources/exhentai/check` | 用尚未儲存的 cookie 測試登入，不寫入設定 |
| GET | `/api/preview?q=&source=all` | 候選清單（每來源預設 5 筆，`limit` 最多 50） |
| GET | `/api/metadata?q=&source=all` | 完整資料（每來源預設 3 筆，`limit` 最多 50） |
| GET | `/api/metadata/{source}/{id}` | 單筆直取，id 格式 `{gid}-{token}` |
| GET/PUT | `/api/settings` | 來源開關、cookie、排除標籤、Fuzz 閾值 |

`PUT /api/settings` 的 cookie 格式為 `{"exhentai_cookie": "ipb_member_id=…; ipb_pass_hash=…; igneous=…"}`，送空字串代表清除。

### client 典型流程

```
1. GET /api/sources                        → 只查 enabled 且 ready 的來源
2. GET /api/preview?q=關鍵字                → 候選清單，由使用者挑選
3. GET /api/metadata/{source}/{id}         → 取得完整資料
```

### 欄位對應

| 欄位 | 內容 |
|---|---|
| `title_cn` | 中文翻譯作品的中文標題（取自 `羅馬字 \| 中文` 的後段） |
| `title_native` / `alt_titles` | 日文（原文）標題 / 羅馬字或英文標題 |
| `authors`、`artists` | `artist:` 標籤 |
| `publisher` | `group:` 標籤（社團） |
| `platform` | 分類（Doujinshi、Manga…） |
| `tags` | 完整標籤，保留命名空間 |
| `rating.score` | 站方 5 分制 × 2，與姊妹作統一為 10 分制 |
| `infobox` | 語言、原作、角色、頁數、上傳者、上傳日期、`tags_by_namespace` |

preview 的 `year` 是**上傳年份**，不是作品出版年份。

### 錯誤

| 狀態 | 意義 |
|---|---|
| `400` | 未知或已停用的來源、cookie 缺少必要欄位 |
| `401` | ExHentai cookie 未設定、無效或帳號無權限 |
| `403` | gallery 屬於排除範圍 |
| `404` | 查無此 id |
| `422` | 參數超出範圍（`limit` 1-50、`fuzz_threshold` 0-100） |
| `502` | 上游錯誤（IP 被暫時封鎖、版面變更、連線失敗） |

`source=all` 時單一來源失敗不影響其他來源；`/api/metadata` 會把失敗原因放在該來源空 entry 的 `infobox.error`。

## MCP server（Streamable HTTP）

本服務同時是一個 **MCP server**，掛在 `http://localhost:7713/mcp`（Streamable HTTP transport），可直接接入任何支援 MCP 的 agent。

四個 metadata-syncer 共用同一組**核心 tools**：

```
list_sources / preview_search / metadata_search / metadata_by_id / get_settings / update_settings
```

本服務額外提供 `check_source`（確認登入是否有效）。

## 運作方式與限制

- 站方搜尋是逐字比對，因此會自動補查繁體 / 簡體；整串標題查不到時，依序改用「去掉括號附註」「再去掉標點」重試
- 只看搜尋結果第一頁（25 筆）再依標題相似度排序；關鍵字太廣時請加標籤條件
- 對外請求間隔至少 1 秒，結果快取 30 分鐘；請求過於頻繁會被站方封鎖 IP

### 排除標籤

帶有排除標籤的 gallery 不會出現在任何結果中，直接用 id 查詢則回 `403`。`/api/metadata` 會在 `infobox.excluded_in_search` 註明該次搜尋隱藏了幾筆。

- **內建（固定）**：涉及未成年角色的標籤，無法以設定關閉，清單見設定頁或 `GET /api/settings` 的 `locked_excluded_tags`
- **自訂**：在設定頁或 `EXTRA_EXCLUDED_TAGS` 加入其他不想看到的標籤。`guro` 會比對所有類別，`female:netorare` 只比對該類別

## 版本

版本號格式為 `vX.YY.ZZ`：

| 位置 | 什麼時候改 | 例子 |
|---|---|---|
| 末 2 碼 | 小更新、錯誤或安全性修正 | `v1.00.00` → `v1.00.01` |
| 中間 2 碼 | 新增功能 | `v1.00.00` → `v1.01.00` |
| 第 1 碼 | 大幅調整，可能不相容舊版 | `v1.00.00` → `v2.00.00` |

執行中的版本可在設定頁標題旁或 `GET /api/version` 查看。版本號只定義在 `backend/app/__init__.py`，發版時改這裡並建立同名的 git tag。

## 授權

[MIT](LICENSE)

## 免責聲明

本工具僅供**個人媒體庫整理**用途，metadata 版權屬原網站所有。請遵守當地法律與來源網站的使用條款。
