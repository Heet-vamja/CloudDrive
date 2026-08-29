from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://clouddrive:clouddrive@localhost:5432/clouddrive"

    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30

    storage_nodes: str = "http://localhost:8001,http://localhost:8002,http://localhost:8003"
    replication_factor: int = 2
    chunk_size_bytes: int = 4 * 1024 * 1024
    max_file_size_bytes: int = 2 * 1024 * 1024 * 1024

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def storage_node_urls(self) -> list[str]:
        return [n.strip() for n in self.storage_nodes.split(",") if n.strip()]

    @property
    def storage_node_ids(self) -> list[str]:
        # netloc (host[:port]) doubles as the node id: in docker-compose that's just the
        # unique service hostname (e.g. "storage-node-1"); locally, host:port disambiguates
        # nodes that share a hostname (e.g. several processes on localhost at different ports).
        from urllib.parse import urlparse

        return [urlparse(url).netloc or url for url in self.storage_node_urls]


@lru_cache
def get_settings() -> Settings:
    return Settings()
