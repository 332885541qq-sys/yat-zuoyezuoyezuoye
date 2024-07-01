"""
MCP (Model Context Protocol) 服务
将测试用例工具暴露为 MCP 标准接口，支持其他 AI 系统调用
"""

import json
import logging
from typing import Any, Sequence

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
    ImageContent,
    EmbeddedResource,
    CallToolResult,
    ErrorData,
)

from app.tools.testcase_tools import (
    GenerateTestCasesTool,
    RetrieveTestCasesTool,
    ReviewTestCasesTool,
    SaveTestCasesTool,
)
from app.services.testcase_generator import TestCaseGenerator
from app.services.rag_service import TestCaseVectorStore
from app.models.ollama_manager import OllamaModelManager

logger = logging.getLogger(__name__)

# ==================== MCP 工具定义 ====================

MCP_TOOLS = [
    Tool(
        name="generate_testcases",
        description="根据需求描述生成测试用例。"
                   "输入需求文本，输出结构化测试用例列表（JSON格式）。"
                   "每个用例包含：id、title、module、preconditions、steps、expected、priority、type。",
        inputSchema={
            "type": "object",
            "properties": {
                "requirement": {"type": "string", "description": "需求描述"},
                "count": {"type": "integer", "default": 10, "description": "生成数量"},
                "module": {"type": "string", "default": "", "description": "所属模块"},
            },
            required": ["requirement"],
        },
    ),
    Tool(
        name="retrieve_testcases",
        description="从向量库检索相关历史测试用例，用于参考和复用。",
        inputSchema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索关键词"},
                "k": {"type": "integer", "default": 5},
                "module": {"type": "string", "default": ""},
            },
            "required": ["query"],
        },
    ),
    Tool(
        name="review_testcases",
        description="评审测试用例质量，给出优化建议。",
        inputSchema={
            "type": "object",
            "properties": {
                "testcases_json": {"type": "string", "description": "测试用例JSON字符串"},
            },
            "required": ["testcases_json"],
        },
    ),
    Tool(
        name="save_testcases",
        description="将测试用例保存到 JSON 文件。",
        inputSchema={
            "type": "object",
            "properties": {
                "testcases_json": {"type": "string"},
                "filename": {"type": "string", "default": ""},
            },
            "required": ["testcases_json"],
        },
    ),
]


class TestCaseMCPServer:
    """测试用例 MCP 服务实现"""

    def __init__(self):
        self.server = Server(settings={"name": "testcase-mcp-server", "version": "1.0.0"})
        self._setup_handlers()

        # 延迟初始化（首次调用时创建）
        self._generator: Optional[TestCaseGenerator] = None
        self._vector_store: Optional[TestCaseVectorStore] = None

    def _get_generator(self) -> TestCaseGenerator:
        if self._generator is None:
            llm = OllamaModelManager.get_llm(temperature=0.1)
            embeddings = OllamaModelManager.get_embeddings(use_ollama=False)
            self._vector_store = TestCaseVectorStore(embeddings=embeddings)
            self._generator = TestCaseGenerator(llm=llm, rag_service=self._vector_store)
        return self._generator

    def _get_vector_store(self) -> TestCaseVectorStore:
        self._get_generator()  # 确保初始化
        return self._vector_store

    def _setup_handlers(self):
        """注册 MCP 协议处理器"""

        @self.server.list_tools()
        async def list_tools() -> list[Tool]:
            return MCP_TOOLS

        @self.server.call_tool()
        async def call_tool(
            name: str,
            arguments: Any,
        ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
            """处理工具调用"""
            try:
                if name == "generate_testcases":
                    result = self._handle_generate(arguments)
                elif name == "retrieve_testcases":
                    result = self._handle_retrieve(arguments)
                elif name == "review_testcases":
                    result = self._handle_review(arguments)
                elif name == "save_testcases":
                    result = self._handle_save(arguments)
                else:
                    raise ValueError(f"未知工具: {name}")

                return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]

            except Exception as e:
                logger.error(f"MCP 工具调用失败 [{name}]: {e}", exc_info=True)
                error_result = {"success": False, "error": str(e)}
                return [TextContent(type="text", text=json.dumps(error_result, ensure_ascii=False))]

    def _handle_generate(self, args: dict) -> dict:
        generator = self._get_generator()
        testcases = generator.generate_testcases(
            requirement=args["requirement"],
            count=args.get("count", 10),
            module=args.get("module", ""),
        )
        return {"success": True, "count": len(testcases), "testcases": testcases}

    def _handle_retrieve(self, args: dict) -> dict:
        vector_store = self._get_vector_store()
        filter_meta = {"module": args["module"]} if args.get("module") else None
        docs = vector_store.similarity_search(
            query=args["query"],
            k=args.get("k", 5),
            filter_metadata=filter_meta,
        )
        results = [
            {
                "id": doc.metadata.get("id", ""),
                "title": doc.metadata.get("title", ""),
                "module": doc.metadata.get("module", ""),
                "content": doc.page_content[:500],
            }
            for doc in docs
        ]
        return {"success": True, "count": len(results), "results": results}

    def _handle_review(self, args: dict) -> dict:
        import json as json_lib
        generator = self._get_generator()
        testcases = json_lib.loads(args["testcases_json"])
        review = generator.review_testcases(testcases)
        return {"success": True, **review}

    def _handle_save(self, args: dict) -> dict:
        import json as json_lib, os
        from datetime import datetime
        testcases = json_lib.loads(args["testcases_json"])
        filename = args.get("filename") or f"testcases_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = os.path.join("./data/exports", filename)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json_lib.dump(testcases, f, ensure_ascii=False, indent=2)
        return {"success": True, "filepath": filepath, "count": len(testcases)}

    async def run(self):
        """启动 MCP 服务（stdio 模式）"""
        logger.info("启动 TestCase MCP Server (stdio 模式)...")
        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                self.server.create_initialization_options(),
            )


if __name__ == "__main__":
    import asyncio
    logging.basicConfig(level=logging.INFO)
    server = TestCaseMCPServer()
    asyncio.run(server.run())
