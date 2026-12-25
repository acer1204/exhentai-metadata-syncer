"""Configuration loaded from env (or .env file)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore")

    cors_origins: str = "*"

    # 啟用的來源（逗號分隔）；停用的來源不參與搜尋
    enabled_sources: str = "ehentai,exhentai"

    # ExHentai 登入 cookie（從瀏覽器取得，設定頁貼上）
    ipb_member_id: str = ""
    ipb_pass_hash: str = ""
    igneous: str = ""

    # 僅供 client 參考，不強制過濾（與 comic / show 版一致）
    fuzz_threshold: int = 75

    # 只搜尋這些語言（逗號分隔，見 clients/language.py）；空白代表不限
    search_languages: str = ""

    # 使用者自訂的排除標籤（逗號分隔）；空字串代表不排除任何標籤
    extra_excluded_tags: str = ""

    # 是否套用內建的未成年角色排除規則（lolicon、shotacon…）。
    # 關閉後只剩自訂標籤生效；下載者可自行決定要「有屏蔽」還是「無屏蔽」版
    built_in_exclusions: bool = True

    # 對同一站台連續請求的最小間隔秒數；E-Hentai 對過快的請求會封鎖 IP
    request_interval: float = 1.0

    # 設定持久化目錄（Docker 內以 env 覆寫為 /app/data）
    data_dir: str = "./data"


settings = Settings()
