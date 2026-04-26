from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    BROKER_URL: str = "http://localhost:7000"
    API_KEY: str = "esca-internal-key" # Default internal key for compute->broker
    E2B_API_KEY: str = "" # Optional, if using e2b's cloud
    COMPUTE_MODE: str = "AUTO" # AUTO, E2B, DOCKER, K8S, SUBPROCESS
    
    class Config:
        env_file = ".env"

settings = Settings()
