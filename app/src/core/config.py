from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "classmate-api"
    cors_origins: list[str] = ["http://localhost:4200"]
    database_url: str = "sqlite:///./data/classmate.db"
    db_host: str | None = None
    db_port: int = 5432
    db_name: str = "appdb"
    db_user: str = "postgres"
    db_password: str | None = None
    timezone: str = "America/Sao_Paulo"
    absence_limit: int = 5
    log_level: str = "INFO"

    @property
    def sqlalchemy_url(self) -> URL:
        if self.db_host:
            return URL.create(
                drivername="postgresql+psycopg",
                username=self.db_user,
                password=self.db_password,
                host=self.db_host,
                port=self.db_port,
                database=self.db_name,
            )
        return make_url(self.database_url)


settings = Settings()
