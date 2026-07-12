from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "local"
    app_mode: str = "local"
    aws_region: str = "ap-south-1"
    bedrock_model_id: str = "apac.amazon.nova-micro-v1:0"
    database_url: str = "sqlite:///./data/demo.db"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
