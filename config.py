from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "MaintainIQ Predictive Maintenance"
    database_url: str = "sqlite:///./predictive_maintenance.db"
    model_artifacts_path: str = "./app/ml/artifacts"
    demo_mode: bool = False
    auto_predict: bool = True
    alert_p3: bool = False
    frontend_origin: str = "http://localhost:5173"
    log_level: str = "INFO"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

@lru_cache
def get_settings() -> Settings:
    return Settings()
