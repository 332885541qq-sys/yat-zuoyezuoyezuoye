"""
测试用例智能系统 - 配置文件
基于 LangChain + MCP + RAG + Ollama
"""

from pydantic_settings import BaseSettings
from typing import List, Optional


class Settings(BaseSettings):
    # ==================== 应用配置 ====================
    APP_NAME: str = "TestCase RAG System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # ==================== Ollama 配置 ====================
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    # 对话/生成模型（推荐 qwen2.5:7b 或 llama3.1:8b）
    OLLAMA_LLM_MODEL: str = "qwen2.5:7b"  # 已下载，中文理解能力更强
    # Embedding 模型（本地 sentence-transformers，不走 Ollama）
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    # Ollama Embedding 模型（可选，使用 nomic-embed-text 等）
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"

    # ==================== 向量数据库配置 ====================
    CHROMA_PERSIST_DIR: str = "./data/vectordb/chroma"
    FAISS_INDEX_DIR: str = "./data/vectordb/faiss"
    COLLECTION_NAME: str = "testcase_collection"
    VECTOR_DIM: int = 384  # all-MiniLM-L6-v2 维度

    # ==================== RAG 配置 ====================
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50
    TOP_K_RETRIEVAL: int = 5
    SCORE_THRESHOLD: float = 0.3

    # ==================== 测试用例生成配置 ====================
    MAX_TESTCASES_PER_REQUEST: int = 20
    DEFAULT_LANGUAGE: str = "zh-CN"  # 测试用例语言

    # ==================== Neo4j 图数据库配置 ====================
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USERNAME: str = "neo4j"
    NEO4J_PASSWORD: str = "Qwe789456123"
    NEO4J_DATABASE: str = "neo4j"

    # ==================== MCP 配置 ====================
    MCP_SERVER_NAME: str = "testcase-mcp-server"
    MCP_SERVER_HOST: str = "localhost"
    MCP_SERVER_PORT: int = 9000

    # ==================== 文件路径 ====================
    DATA_DIR: str = "./data"
    SAMPLE_DIR: str = "./data/samples"
    UPLOAD_DIR: str = "./data/uploads"
    EXPORT_DIR: str = "./data/exports"
    WEB_STATIC_DIR: str = "./src/web/static"

    # ==================== CORS ====================
    CORS_ORIGINS: List[str] = ["*"]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

# ==================== 数据库连接配置（字典形式，供 datasync 模块使用）====================
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "123456",
    "database": "mall",
    "charset": "utf8mb4",
}

NEO4J_CONFIG = {
    "uri": "neo4j://localhost:7687",
    "user": "neo4j",
    "password": "Qwe789456123",
}
