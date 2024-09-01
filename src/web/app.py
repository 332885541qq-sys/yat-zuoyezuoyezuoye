import sys
from pathlib import Path

# 将项目根目录加入sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
    sys.path.insert(0, str(PROJECT_ROOT / "src" / "web"))

import uvicorn
from fastapi import FastAPI
from starlette.responses import RedirectResponse
from starlette.staticfiles import StaticFiles

from config import config
from schemas import Question, Answer

fastApi = FastAPI()
fastApi.mount("/static", StaticFiles(directory=str(config.WEB_STATIC_DIR)), name="static")

# 初始化聊天服务（延迟加载，失败不崩溃）
service = None
try:
    from service import ChatService
    service = ChatService()
except Exception as e:
    print(f"[严重] ChatService 初始化失败：{e}")
    service = None


@fastApi.get("/")
def read_root():
    return RedirectResponse("/static/index.html")


@fastApi.post("/api/chat")
def read_item(question: Question) -> Answer:
    try:
        if service:
            result = service.chat(question.message)
        else:
            result = f"服务未完全初始化，已收到你的问题：{question.message}"
        return Answer(message=result)
    except Exception as e:
        print(f"/api/chat 异常：{e}")
        return Answer(message=f"服务器处理失败：{e}")


if __name__ == '__main__':
    uvicorn.run('app:fastApi', host='0.0.0.0', port=9863)
