from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    _env_path = Path(__file__).resolve().parents[1] / ".env"  # python/.env
    model_config = SettingsConfigDict(env_file=str(_env_path), env_file_encoding="utf-8", extra="ignore")

    # ── Branding (customize for your club) ──────────────
    app_name: str = Field(default="常网俱乐部", validation_alias="APP_NAME")
    org_name: str = Field(default="常网俱乐部", validation_alias="ORG_NAME")
    member_id_label: str = Field(default="会员编号", validation_alias="MEMBER_ID_LABEL")
    email_domain: str = Field(default="", validation_alias="EMAIL_DOMAIN")  # e.g. "student.university.edu"

    # ── Database ────────────────────────────────────────
    db_type: str = Field(default="sqlite", validation_alias="DB_TYPE")
    db_host: str = Field(default="127.0.0.1", validation_alias="DB_HOST")
    db_port: int = Field(default=3306, validation_alias="DB_PORT")
    db_name: str = Field(default="badminton1", validation_alias="DB_NAME")
    db_user: str = Field(default="root", validation_alias="DB_USER")
    db_password: str = Field(default="", validation_alias="DB_PASSWORD")

    sqlite_path: Path = Path("cz-tennis-club.sqlite3")
    bootstrap_admin_password: str = ""
    production: bool = False
    cors_origins: list[str] = Field(default_factory=list)
    public_origin: str = ""
    member_session_idle_days: int = Field(default=90, gt=0)
    member_session_absolute_days: int = Field(default=365, gt=0)
    member_session_max_devices: int = Field(default=5, gt=0)
    member_session_touch_interval_seconds: int = Field(default=86400, gt=0)
    admin_session_idle_hours: int = Field(default=12, gt=0)
    admin_session_absolute_days: int = Field(default=7, gt=0)
    admin_session_max_devices: int = Field(default=2, gt=0)
    admin_session_touch_interval_seconds: int = Field(default=900, gt=0)
    wechat_web_app_id: str = ""
    wechat_web_secret: str = ""
    wechat_oa_app_id: str = ""
    wechat_oa_secret: str = ""
    wechat_oa_login_enabled: bool = True
    wechat_share_enabled: bool = False
    event_share_secret: str = ""
    wechat_union_namespace: str = ""

    # ── SMTP (optional) ─────────────────────────────────
    smtp_host: str | None = Field(default=None, validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SMTP_PORT")
    smtp_user: str | None = Field(default=None, validation_alias="SMTP_USER")
    smtp_password: str | None = Field(default=None, validation_alias="SMTP_PASSWORD")
    smtp_from: str | None = Field(default=None, validation_alias="SMTP_FROM")

    # ── Server ──────────────────────────────────────────
    port: int = Field(default=8081, validation_alias="PORT")

    @property
    def is_sqlite(self) -> bool:
        return self.db_type.lower() == "sqlite"

    @property
    def sqlalchemy_url(self) -> str:
        if self.is_sqlite:
            db_path = self.sqlite_path.resolve()
            return f"sqlite:///{db_path}"
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )


settings = Settings()
