"""应用配置管理。"""

from typing import Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置项定义。"""

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local-native"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="allow"
    )

    # 应用基础配置
    APP_NAME: str = "AI-Agent-Education-Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"
    PUBLIC_WEB_DOMAIN: str = ""
    PUBLIC_WEB_SCHEME: str = "https"
    APP_BASE_URL: str = ""
    API_PUBLIC_BASE_URL: str = ""

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_value(cls, value):
        if isinstance(value, bool):
            return value
        if value is None:
            return False

        normalized = str(value).strip().lower()
        if normalized in {"1", "true", "yes", "on", "debug", "development", "dev"}:
            return True
        if normalized in {"0", "false", "no", "off", "release", "prod", "production"}:
            return False
        return False

    # 服务监听配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # 主数据库配置
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "edu_platform"
    POSTGRES_DATABASE_URL: Optional[str] = None

    # TimescaleDB (时序数据库)
    TIMESCALEDB_HOST: str = "localhost"
    TIMESCALEDB_PORT: int = 5433
    TIMESCALEDB_USER: str = "postgres"
    TIMESCALEDB_PASSWORD: str = "postgres"
    TIMESCALEDB_DB: str = "timeseries"

    def get_postgres_url(self, database: str = None) -> str:
        """Get PostgreSQL connection URL."""
        db = database or self.POSTGRES_DB
        if self.POSTGRES_DATABASE_URL:
            return self.POSTGRES_DATABASE_URL
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{db}"

    def get_postgres_sync_url(self, database: str = None) -> str:
        """Get PostgreSQL sync connection URL."""
        db = database or self.POSTGRES_DB
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{db}"

    def get_timescaledb_url(self) -> str:
        """Get TimescaleDB connection URL."""
        return f"postgresql://{self.TIMESCALEDB_USER}:{self.TIMESCALEDB_PASSWORD}@{self.TIMESCALEDB_HOST}:{self.TIMESCALEDB_PORT}/{self.TIMESCALEDB_DB}"

    def get_timescaledb_async_url(self) -> str:
        """Get TimescaleDB async connection URL."""
        return f"postgresql+asyncpg://{self.TIMESCALEDB_USER}:{self.TIMESCALEDB_PASSWORD}@{self.TIMESCALEDB_HOST}:{self.TIMESCALEDB_PORT}/{self.TIMESCALEDB_DB}"

    # Redis 配置
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = None
    REDIS_DB: int = 0
    REDIS_URL: Optional[str] = None

    def get_redis_url(self) -> str:
        """Get Redis connection URL."""
        if self.REDIS_URL:
            return self.REDIS_URL
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # Neo4j 配置
    NEO4J_HOST: str = "localhost"
    NEO4J_PORT: int = 7687
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "neo4j"
    NEO4J_DATABASE: str = "neo4j"

    def get_neo4j_url(self) -> str:
        """Get Neo4j connection URL."""
        return f"bolt://{self.NEO4J_HOST}:{self.NEO4J_PORT}"

    # TimescaleDB 配置
    TIMESCALEDB_HOST: str = "localhost"
    TIMESCALEDB_PORT: int = 5432
    TIMESCALEDB_USER: str = "postgres"
    TIMESCALEDB_PASSWORD: str = "postgres"
    TIMESCALEDB_DB: str = "timeseries"

    # MinIO 配置
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_SECURE: bool = False
    MINIO_BUCKET_HOMEWORK: str = "edu-homework"
    MINIO_BUCKET_COURSEWARE: str = "edu-courseware"
    MINIO_BUCKET_LAKE: str = "edu-lake"

    # RabbitMQ 配置
    RABBITMQ_HOST: str = "localhost"
    RABBITMQ_PORT: int = 5672
    RABBITMQ_USER: str = "guest"
    RABBITMQ_PASSWORD: str = "guest"
    RABBITMQ_VHOST: str = "/"

    def get_rabbitmq_url(self) -> str:
        """Get RabbitMQ connection URL."""
        return f"amqp://{self.RABBITMQ_USER}:{self.RABBITMQ_PASSWORD}@{self.RABBITMQ_HOST}:{self.RABBITMQ_PORT}/{self.RABBITMQ_VHOST}"

    # Kafka 配置
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"

    # JWT 配置
    SECRET_KEY: str = "your-secret-key-change-in-production"
    CREDENTIAL_ENCRYPTION_KEY: Optional[str] = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Kimi 接口配置
    KIMI_API_KEY: Optional[str] = None
    KIMI_API_ENDPOINT: str = "https://api.moonshot.cn/v1"
    KIMI_MODEL: str = "kimi-k2.5"
    KIMI_TIMEOUT: int = 30
    KIMI_ASSIST_MODE: str = "always"
    KIMI_ASSIST_MIN_CONFIDENCE: float = 0.85
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_API_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_API_BASE_URL: str = "https://api.anthropic.com"
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-latest"
    QWEN_API_KEY: Optional[str] = None
    QWEN_API_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    QWEN_MODEL: str = "qwen-max"
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_API_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # Tavily API (网络搜索)
    TAVILY_API_KEY: Optional[str] = None

    # Elasticsearch 配置
    ELASTICSEARCH_HOST: str = "localhost"
    ELASTICSEARCH_PORT: int = 9200
    ELASTICSEARCH_SCHEME: str = "http"
    ELASTICSEARCH_INDEX: str = "edu_knowledge"
    ELASTICSEARCH_USERNAME: Optional[str] = None
    ELASTICSEARCH_PASSWORD: Optional[str] = None
    HUGGINGFACE_ENDPOINT: str = "https://hf-mirror.com"
    HUGGINGFACE_CACHE_DIR: str = "runtime/native/hf-cache"

    def get_elasticsearch_url(self) -> str:
        """Get Elasticsearch connection URL."""
        # 注意：ES 启用了 HTTPS
        scheme = (self.ELASTICSEARCH_SCHEME or "http").strip().lower() or "http"
        return f"{scheme}://{self.ELASTICSEARCH_HOST}:{self.ELASTICSEARCH_PORT}"

    # FAISS 向量索引配置
    FAISS_INDEX_TYPE: str = "IVF4096,PQ16"
    FAISS_DIMENSION: int = 384
    FAISS_NLIST: int = 4096
    FAISS_NPROBE: int = 32

    # 向量模型配置
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DEVICE: str = "cpu"  # cpu or cuda
    EMBEDDING_BATCH_SIZE: int = 64
    EMBEDDING_MAX_LENGTH: int = 512
    EMBEDDING_DIMENSION: int = 384  # all-MiniLM-L6-v2 outputs 384-dimensional vectors

    # 重排模型配置
    CROSS_ENCODER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    RESEARCH_EMBEDDING_MODEL: str = "BAAI/bge-m3"
    RESEARCH_STRONG_RERANKER_MODEL: str = "BAAI/bge-reranker-large"
    RESEARCH_PRECISE_RETRIEVER_MODEL: str = "colbert-ir/colbertv2.0"
    RESEARCH_GLOBAL_ENGINE: str = "lightrag"
    RESEARCH_VLM_MODEL: str = "Qwen/Qwen2.5-VL-7B-Instruct-AWQ"
    RESEARCH_VLM_ENDPOINT: str = "http://127.0.0.1:8010"
    RESEARCH_VLM_TIMEOUT: int = 20
    RESEARCH_VLM_DEVICE_HINT: str = "cuda"
    RESEARCH_FINAL_GENERATION_MODEL: str = "kimi-k2.5"
    RESEARCH_INDEX_VERSION: str = "2026.04"
    RESEARCH_INDEX_BUILDER_VERSION: str = "research_v2"
    RESEARCH_DEVICE_HINT: str = "cuda"
    RESEARCH_PRELOAD_EMBEDDING: bool = True
    RESEARCH_PRELOAD_RERANKER_BASE: bool = True
    RESEARCH_PRELOAD_HEAVY_RERANKER: bool = False
    RESEARCH_PRELOAD_VLM: bool = False
    LOCAL_NATIVE_RUNTIME_ROOT: Optional[str] = None

    # 限流配置
    RATE_LIMIT_PER_MINUTE: int = 60

    # 跨域配置
    CORS_ORIGINS: list = ["*"]

    # Consul 配置
    CONSUL_HOST: str = "localhost"
    CONSUL_PORT: int = 8500

    # etcd 配置中心
    ETCD_HOST: str = "localhost"
    ETCD_PORT: int = 2379


@lru_cache()
def get_settings() -> Settings:
    """返回配置单例。"""
    return Settings()


settings = get_settings()
