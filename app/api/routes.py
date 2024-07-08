"""
FastAPI 路由 - RESTful API 接口
提供测试用例生成、检索、评审等 HTTP 接口
"""

import logging
import json
from typing import List, Dict, Any, Optional
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import StreamingResponse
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


# ==================== Excel 导出接口 ====================

@router.post("/export/excel")
async def export_testcases_excel(testcases_json: str = Form(...), filename: str = Form("testcases.xlsx")):
    """
    导出测试用例为 Excel 文件
    返回 Excel 文件流（直接下载）
    """
    import json as json_lib
    import io
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from fastapi.responses import StreamingResponse
    from datetime import datetime
    
    try:
        # 解析测试用例 JSON
        testcases = json_lib.loads(testcases_json)
        
        # 创建 Excel 工作簿
        wb = Workbook()
        ws = wb.active
        ws.title = "测试用例"
        
        # 定义样式
        header_font = Font(name='微软雅黑', size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # 表头
        headers = ["用例编号", "用例标题", "所属模块", "前置条件", "测试步骤", "预期结果", "优先级", "用例类型"]
        ws.append(headers)
        
        # 设置表头样式
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = border
        
        # 填充数据
        for row_num, tc in enumerate(testcases, 2):
            # 用例编号
            ws.cell(row=row_num, column=1, value=tc.get("id", f"TC{row_num-1:03d}"))
            
            # 用例标题
            ws.cell(row=row_num, column=2, value=tc.get("title", ""))
            
            # 所属模块
            ws.cell(row=row_num, column=3, value=tc.get("module", "未分类"))
            
            # 前置条件
            ws.cell(row=row_num, column=4, value=tc.get("preconditions", ""))
            
            # 测试步骤（数组转字符串）
            steps = tc.get("steps", [])
            if isinstance(steps, list):
                steps_text = "\n".join([f"{i+1}. {step}" for i, step in enumerate(steps)])
            else:
                steps_text = str(steps)
            ws.cell(row=row_num, column=5, value=steps_text)
            
            # 预期结果
            ws.cell(row=row_num, column=6, value=tc.get("expected", ""))
            
            # 优先级
            priority = tc.get("priority", "P1")
            ws.cell(row=row_num, column=7, value=priority)
            
            # 用例类型
            ws.cell(row=row_num, column=8, value=tc.get("type", "功能"))
            
            # 设置单元格样式
            for col_num in range(1, 9):
                cell = ws.cell(row=row_num, column=col_num)
                cell.border = border
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                
                # 优先级列着色
                if col_num == 7:
                    if priority == "P0":
                        cell.fill = PatternFill(start_color="FFE7E6", end_color="FFE7E6", fill_type="solid")
                        cell.font = Font(name='微软雅黑', size=10, color="C00000", bold=True)
                    elif priority == "P1":
                        cell.fill = PatternFill(start_color="FFF4E6", end_color="FFF4E6", fill_type="solid")
                        cell.font = Font(name='微软雅黑', size=10, color="ED7D31", bold=True)
                    else:
                        cell.fill = PatternFill(start_color="E7F6E7", end_color="E7F6E7", fill_type="solid")
                        cell.font = Font(name='微软雅黑', size=10, color="70AD47", bold=True)
        
        # 调整列宽
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 30
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 25
        ws.column_dimensions['E'].width = 40
        ws.column_dimensions['F'].width = 30
        ws.column_dimensions['G'].width = 10
        ws.column_dimensions['H'].width = 12
        
        # 冻结首行
        ws.freeze_panes = 'A2'
        
        # 保存到内存
        excel_buffer = io.BytesIO()
        wb.save(excel_buffer)
        excel_buffer.seek(0)
        
        # 返回文件流
        if not filename.endswith(".xlsx"):
            filename = filename + ".xlsx"
        
        headers = {
            "Content-Disposition": f"attachment; filename={filename}",
            "Access-Control-Expose-Headers": "Content-Disposition",
        }
        
        return StreamingResponse(
            excel_buffer,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers=headers,
        )
        
    except Exception as e:
        logger.error(f"Excel 导出失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
