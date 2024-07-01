"""
LangChain Tools - 为 Agent 提供工具调用能力
包含：生成用例、检索用例、评审用例等工具
"""

import json
import logging
from typing import List, Dict, Any, Optional, Type

from langchain_core.tools import BaseTool
from langchain_core.language_models import BaseLLM
from pydantic import BaseModel, Field

from app.services.testcase_generator import TestCaseGenerator
from app.services.rag_service import TestCaseVectorStore

logger = logging.getLogger(__name__)


class GenerateTestCasesInput(BaseModel):
    requirement: str = Field(description="需求描述，可以是功能需求、用户故事等")
    count: int = Field(default=10, description="期望生成的测试用例数量，默认10")
    module: str = Field(default="", description="所属模块名称")


class GenerateTestCasesTool(BaseTool):
    """工具：根据需求生成测试用例"""

    name: str = "generate_testcases"
    description: str = (
        "根据需求描述自动生成测试用例。"
        "输入需求文本，输出结构化的测试用例列表，包含用例编号、标题、步骤、预期结果、优先级等。"
    )
    args_schema: Type[BaseModel] = GenerateTestCasesInput

    def __init__(self, generator: TestCaseGenerator):
        super().__init__()
        self.generator = generator

    def _run(self, requirement: str, count: int = 10, module: str = "") -> str:
        try:
            testcases = self.generator.generate_testcases(
                requirement=requirement,
                count=count,
                module=module,
            )
            return json.dumps({
                "success": True,
                "count": len(testcases),
                "testcases": testcases,
            }, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"生成测试用例失败: {e}")
            return json.dumps({
                "success": False,
                "error": str(e),
            }, ensure_ascii=False)

    async def _arun(self, **kwargs) -> str:
        return self._run(**kwargs)


class RetrieveTestCasesInput(BaseModel):
    query: str = Field(description="检索关键词或问题描述")
    k: int = Field(default=5, description="返回最相关的 k 个结果，默认5")
    module: str = Field(default="", description="按模块过滤（可选）")


class RetrieveTestCasesTool(BaseTool):
    """工具：从 RAG 向量库检索历史测试用例"""

    name: str = "retrieve_testcases"
    description: str = (
        "从测试用例知识库中检索相关的历史测试用例。"
        "输入查询关键词，返回最相关的测试用例，可用于参考、复用或避免重复。"
    )
    args_schema: Type[BaseModel] = RetrieveTestCasesInput

    def __init__(self, vector_store: TestCaseVectorStore):
        super().__init__()
        self.vector_store = vector_store

    def _run(self, query: str, k: int = 5, module: str = "") -> str:
        try:
            filter_meta = {"module": module} if module else None
            docs = self.vector_store.similarity_search(query, k=k, filter_metadata=filter_meta)

            results = []
            for doc in docs:
                results.append({
                    "id": doc.metadata.get("id", ""),
                    "title": doc.metadata.get("title", ""),
                    "module": doc.metadata.get("module", ""),
                    "priority": doc.metadata.get("priority", ""),
                    "content": doc.page_content[:300],
                })

            return json.dumps({
                "success": True,
                "count": len(results),
                "results": results,
            }, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"检索失败: {e}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)

    async def _arun(self, **kwargs) -> str:
        return self._run(**kwargs)


class ReviewTestCasesInput(BaseModel):
    testcases_json: str = Field(description="待评审的测试用例 JSON 字符串")


class ReviewTestCasesTool(BaseTool):
    """工具：评审测试用例质量"""

    name: str = "review_testcases"
    description: str = (
        "对测试用例进行质量评审，从覆盖率、清晰度、可验证性、完整性、冗余度等维度评分，并给出优化建议。"
    )
    args_schema: Type[BaseModel] = ReviewTestCasesInput

    def __init__(self, generator: TestCaseGenerator):
        super().__init__()
        self.generator = generator

    def _run(self, testcases_json: str) -> str:
        try:
            testcases = json.loads(testcases_json)
            review_result = self.generator.review_testcases(testcases)
            return json.dumps({
                "success": True,
                **review_result,
            }, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"评审失败: {e}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)

    async def _arun(self, **kwargs) -> str:
        return self._run(**kwargs)


class SaveTestCasesInput(BaseModel):
    testcases_json: str = Field(description="测试用例 JSON 字符串")
    filename: str = Field(default="", description="保存文件名（可选）")


class SaveTestCasesTool(BaseTool):
    """工具：保存测试用例到文件"""

    name: str = "save_testcases"
    description: str = "将测试用例保存到 JSON 文件，便于后续管理和复用。"
    args_schema: Type[BaseModel] = SaveTestCasesInput

    def __init__(self, save_dir: str = "./data/exports"):
        super().__init__()
        self.save_dir = save_dir
        import os
        os.makedirs(save_dir, exist_ok=True)

    def _run(self, testcases_json: str, filename: str = "") -> str:
        try:
            import os
            from datetime import datetime
            testcases = json.loads(testcases_json)

            if not filename:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"testcases_{timestamp}.json"

            filepath = os.path.join(self.save_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(testcases, f, ensure_ascii=False, indent=2)

            return json.dumps({
                "success": True,
                "filepath": filepath,
                "count": len(testcases),
            }, ensure_ascii=False)
        except Exception as e:
            logger.error(f"保存失败: {e}")
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)

    async def _arun(self, **kwargs) -> str:
        return self._run(**kwargs)


def get_all_tools(
    generator: TestCaseGenerator,
    vector_store: TestCaseVectorStore,
) -> List[BaseTool]:
    """获取所有工具列表（用于 Agent 初始化）"""
    return [
        GenerateTestCasesTool(generator),
        RetrieveTestCasesTool(vector_store),
        ReviewTestCasesTool(generator),
        SaveTestCasesTool(),
    ]
