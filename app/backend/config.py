from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "local"
    app_mode: str = "local"
    aws_region: str = "us-east-1"
    agent_runtime_arn: str = ""
    bedrock_model_id: str = "apac.amazon.nova-micro-v1:0"
    backend_root_path: str = ""
    database_url: str = "sqlite:///./data/demo.db"
    backend_url: str = "http://localhost:8000"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
