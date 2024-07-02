"""
FastAPI 路由 - RESTful API 接口
提供测试用例生成、检索、评审等 HTTP 接口
"""

import logging
import json
from typing import List, Dict, Any, Optional
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel

from app.models.ollama_manager import OllamaModelManager
from app.services.testcase_generator import TestCaseGenerator, TestCaseAgent
from app.services.rag_service import TestCaseVectorStore

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")

# ==================== 全局服务实例（延迟初始化）====================
_llm = None
_embeddings = None
_rag_service = None
_generator = None


def _get_llm():
    global _llm
    if _llm is None:
        _llm = OllamaModelManager.get_llm(temperature=0.1)
    return _llm


def _get_embeddings():
    global _embeddings
    if _embeddings is None:
        _embeddings = OllamaModelManager.get_embeddings(use_ollama=False)
    return _embeddings


def _get_rag_service():
    global _rag_service
    if _rag_service is None:
        _rag_service = TestCaseVectorStore(embeddings=_get_embeddings())
    return _rag_service


def _get_generator():
    global _generator
    if _generator is None:
        _generator = TestCaseGenerator(llm=_get_llm(), rag_service=_get_rag_service())
    return _generator


# ==================== 请求/响应模型 ====================

class GenerateRequest(BaseModel):
    requirement: str
    count: int = 10
    module: str = ""
    use_rag: bool = True
    self_refine: bool = False  # 是否启用自优化


class GenerateResponse(BaseModel):
    success: bool
    count: int
    testcases: List[Dict[str, Any]]
    message: str = ""


class RetrieveRequest(BaseModel):
    query: str
    k: int = 5
    module: str = ""


class ReviewRequest(BaseModel):
    testcases: List[Dict[str, Any]]


class ReviewResponse(BaseModel):
    success: bool
    scores: Dict[str, float] = {}
    suggestions: List[str] = []
    raw_result: str = ""


class RagQARequest(BaseModel):
    question: str


# ==================== API 路由 ====================

@router.get("/health")
def health_check():
    """健康检查"""
    return {"status": "ok", "service": "testcase-rag-system"}


@router.post("/generate", response_model=GenerateResponse)
def generate_testcases(req: GenerateRequest):
    """
    根据需求生成测试用例
    - use_rag: 是否参考历史用例
    - self_refine: 是否启用自优化（生成→评审→优化循环）
    """
    try:
        generator = _get_generator()

        if req.self_refine:
            agent = TestCaseAgent(llm=_get_llm(), rag_service=_get_rag_service())
            testcases = agent.generate_with_self_refinement(
                requirement=req.requirement,
                count=req.count,
            )
        else:
            testcases = generator.generate_testcases(
                requirement=req.requirement,
                count=req.count,
                module=req.module,
                use_rag=req.use_rag,
            )

        return GenerateResponse(
            success=True,
            count=len(testcases),
            testcases=testcases,
            message=f"成功生成 {len(testcases)} 个测试用例",
        )
    except Exception as e:
        logger.error(f"生成失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/retrieve")
def retrieve_testcases(req: RetrieveRequest):
    """从向量库检索相关测试用例"""
    try:
        rag = _get_rag_service()
        filter_meta = {"module": req.module} if req.module else None
        docs = rag.similarity_search(req.query, k=req.k, filter_metadata=filter_meta)

        results = [
            {
                "id": doc.metadata.get("id", ""),
                "title": doc.metadata.get("title", ""),
                "module": doc.metadata.get("module", ""),
                "priority": doc.metadata.get("priority", ""),
                "type": doc.metadata.get("type", ""),
                "content": doc.page_content,
                "score": None,  # similarity_search_with_score 才有
            }
            for doc in docs
        ]

        return {"success": True, "count": len(results), "results": results}
    except Exception as e:
        logger.error(f"检索失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/review", response_model=ReviewResponse)
def review_testcases(req: ReviewRequest):
    """评审测试用例质量"""
    try:
        generator = _get_generator()
        result = generator.review_testcases(req.testcases)
        return ReviewResponse(success=True, **result)
    except Exception as e:
        logger.error(f"评审失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/qa")
def rag_qa(req: RagQARequest):
    """基于 RAG 知识库的问答（测试用例顾问）"""
    try:
        generator = _get_generator()
        answer = generator.rag_qa(req.question)
        return {"success": True, "answer": answer}
    except Exception as e:
        logger.error(f"问答失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload")
async def upload_testcases(file: UploadFile = File(...)):
    """
    上传测试用例文件（JSON/TXT/MD）
    自动解析并存入向量库
    """
    try:
        file_path = Path(f"./data/uploads/{file.filename}")
        file_path.parent.mkdir(parents=True, exist_ok=True)

        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        rag = _get_rag_service()
        count = rag.add_documents_from_file(str(file_path))

        return {
            "success": True,
            "message": f"成功导入 {count} 个测试用例",
            "count": count,
        }
    except Exception as e:
        logger.error(f"上传失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
def get_stats():
    """获取向量库统计信息"""
    try:
        rag = _get_rag_service()
        return {"success": True, **rag.get_collection_stats()}
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        return {"success": False, "error": str(e)}


@router.post("/ollama/pull")
def pull_ollama_model(model_name: str = Form(...)):
    """拉取 Ollama 模型（如 qwen2.5:7b）"""
    import subprocess
    try:
        result = subprocess.run(
            ["ollama", "pull", model_name],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if result.returncode == 0:
            # 重置模型实例，下次使用新模型
            from app.models.ollama_manager import OllamaModelManager
            OllamaModelManager.reset()
            return {"success": True, "message": f"模型 {model_name} 拉取成功"}
        else:
            return {"success": False, "error": result.stderr}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/save")
def save_testcases(testcases_json: str = Form(...), filename: str = Form("")):
    """保存测试用例到文件"""
    import json as json_lib
    from datetime import datetime
    from pathlib import Path

    try:
        testcases = json_lib.loads(testcases_json)
        export_dir = Path("./data/exports")
        export_dir.mkdir(parents=True, exist_ok=True)

        if not filename:
            filename = f"testcases_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        filepath = export_dir / filename
        with open(filepath, "w", encoding="utf-8") as f:
            json_lib.dump(testcases, f, ensure_ascii=False, indent=2)

        return {"success": True, "filepath": str(filepath), "count": len(testcases)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 微调相关接口 ====================

class FineTuneRequest(BaseModel):
    model_name: str = "unsloth/Qwen2.5-7B-Instruct-bnb-4bit"
    num_epochs: int = 3
    learning_rate: float = 2.0e-4
    batch_size: int = 2
    lora_r: int = 16


class FineTuneResponse(BaseModel):
    success: bool
    message: str = ""
    task_id: str = ""


@router.get("/finetune/status")
def get_finetune_status():
    """获取微调任务状态"""
    import pickle
    from pathlib import Path
    
    status_file = Path("./models/fine_tuned/status.pkl")
    if status_file.exists():
        with open(status_file, "rb") as f:
            status = pickle.load(f)
        return {"success": True, **status}
    else:
        return {
            "success": True,
            "status": "idle",
            "message": "暂无微调任务",
        }


@router.post("/finetune/prepare-data")
def prepare_training_data():
    """准备训练数据（从 sample_testcases.json 生成）"""
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent.parent))
        
        from data.fine_tuning.prepare_data import main as prepare_main
        import io
        import contextlib
        
        # 捕获输出
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            prepare_main()
        
        return {
            "success": True,
            "message": "训练数据准备完成",
            "output": output.getvalue(),
        }
    except Exception as e:
        logger.error(f"准备训练数据失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/finetune/start", response_model=FineTuneResponse)
def start_finetune(req: FineTuneRequest):
    """
    启动微调任务（异步）
    注意：微调需要 GPU 支持，会在后台运行
    """
    import threading
    import uuid
    from pathlib import Path
    
    task_id = str(uuid.uuid4())[:8]
    
    def run_finetune():
        """后台运行微调"""
        import pickle
        from pathlib import Path as P
        
        status = {
            "status": "running",
            "task_id": task_id,
            "model_name": req.model_name,
            "progress": 0,
            "message": "正在初始化...",
        }
        
        status_file = P("./models/fine_tuned/status.pkl")
        status_file.parent.mkdir(parents=True, exist_ok=True)
        with open(status_file, "wb") as f:
            pickle.dump(status, f)
        
        try:
            from app.services.fine_tuning_service import FineTuningService
            
            service = FineTuningService()
            service.data_path = "data/fine_tuning/train.jsonl"
            service.output_dir = f"models/fine_tuned/{task_id}"
            
            result = service.train(
                model_name=req.model_name,
                num_train_epochs=req.num_epochs,
                learning_rate=req.learning_rate,
                batch_size=req.batch_size,
                lora_r=req.lora_r,
            )
            
            status.update({
                "status": "completed",
                "progress": 100,
                "message": "微调完成",
                "result": result,
            })
            
        except Exception as e:
            logger.error(f"微调失败: {e}", exc_info=True)
            status.update({
                "status": "failed",
                "progress": 0,
                "message": f"微调失败: {str(e)}",
            })
        
        with open(status_file, "wb") as f:
            pickle.dump(status, f)
    
    # 启动后台线程
    thread = threading.Thread(target=run_finetune, daemon=True)
    thread.start()
    
    return FineTuneResponse(
        success=True,
        message="微调任务已启动，请在 /finetune/status 查看进度",
        task_id=task_id,
    )


@router.get("/finetune/models")
def list_finetuned_models():
    """列出已微调的模型"""
    from pathlib import Path
    
    models_dir = Path("./models/fine_tuned")
    if not models_dir.exists():
        return {"success": True, "models": []}
    
    models = []
    for d in models_dir.iterdir():
        if d.is_dir() and (d / "lora").exists():
            models.append({
                "id": d.name,
                "path": str(d / "lora"),
                "gguf_path": str(d / "gguf") if (d / "gguf").exists() else None,
            })
    
    return {"success": True, "models": models}
