"""
FastAPI 主应用入口
启动 Web 服务，提供 API 和前端界面
"""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from config.settings import settings
from app.api.routes import router as api_router

# ==================== 日志配置 ====================
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ==================== FastAPI 应用 ====================
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="基于 LangChain + MCP + RAG + Ollama 的智能测试用例系统",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ==================== CORS ====================
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 响应头中间件（确保 UTF-8 编码）====================
@app.middleware("http")
async def add_charset_middleware(request, call_next):
    """确保所有响应都包含正确的 UTF-8 编码声明"""
    response = await call_next(request)
    if "content-type" in response.headers:
        if "text/html" in response.headers["content-type"]:
            response.headers["content-type"] = "text/html; charset=utf-8"
        elif "application/json" in response.headers["content-type"]:
            response.headers["content-type"] = "application/json; charset=utf-8"
    return response

# ==================== 静态文件 & 模板 ====================
BASE_DIR = Path(__file__).parent.parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "frontend" / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "frontend" / "templates")

# ==================== 路由注册 ====================
app.include_router(api_router)


@app.get("/")
def root():
    """首页 - 重定向到前端界面"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/ui/")


@app.get("/ui/")
def index_page():
    """前端 UI 页面"""
    from fastapi.responses import HTMLResponse
    html_path = BASE_DIR / "frontend" / "templates" / "index.html"
    if html_path.exists():
        return HTMLResponse(content=html_path.read_text(encoding="utf-8"))
    return {"message": "前端文件不存在，请访问 /docs 使用 API"}


@app.on_event("startup")
async def startup_event():
    """启动时检查 Ollama 连接"""
    logger.info(f"正在启动 {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"Ollama URL: {settings.OLLAMA_BASE_URL}")
    logger.info(f"LLM 模型: {settings.OLLAMA_LLM_MODEL}")
    logger.info(f"Embedding 模型: {settings.EMBEDDING_MODEL}")
    # 预初始化（可选，加速首次请求）
    try:
        from app.models.ollama_manager import OllamaModelManager
        OllamaModelManager.get_llm()
        logger.info("LLM 模型预加载成功")
    except Exception as e:
        logger.warning(f"LLM 预加载失败（不影响启动）: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info" if settings.DEBUG else "warning",
    )
