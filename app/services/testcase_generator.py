"""
测试用例生成服务
基于 LangChain + RAG 实现智能测试用例生成
兼容 LangChain 1.x 版本（移除已废弃的 chains 导入）
"""

import logging
import json
import re
from typing import List, Dict, Any, Optional

from langchain_core.language_models import BaseLLM
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app.models.ollama_manager import (
    TESTCASE_GENERATION_PROMPT,
    TESTCASE_REVIEW_PROMPT,
    RAG_RETRIEVAL_PROMPT,
)
from config.settings import settings

logger = logging.getLogger(__name__)


def _build_chain(llm: BaseLLM, prompt_template: str):
    """构建 LangChain 链（兼容 0.3+ 和 1.x）"""
    prompt = ChatPromptTemplate.from_template(prompt_template)
    return prompt | llm | StrOutputParser()


class TestCaseGenerator:
    """测试用例生成器（核心服务）"""

    def __init__(self, llm: BaseLLM, rag_service=None):
        """
        Args:
            llm: Ollama LLM 实例
            rag_service: RAG 向量库服务（可选，用于参考历史用例）
        """
        self.llm = llm
        self.rag_service = rag_service

    def generate_testcases(
        self,
        requirement: str,
        count: int = 10,
        module: str = "",
        use_rag: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        根据需求描述生成测试用例

        Args:
            requirement: 需求描述文本
            count: 期望生成的用例数量
            module: 所属模块（用于分类）
            use_rag: 是否使用 RAG 检索历史用例作为参考

        Returns:
            测试用例列表（字典格式）
        """
        logger.info(f"开始生成测试用例，需求长度: {len(requirement)} 字符")

        # 如果使用 RAG，先检索相关历史用例
        rag_context = ""
        if use_rag and self.rag_service:
            try:
                relevant_docs = self.rag_service.similarity_search(
                    query=requirement, k=3
                )
                rag_context = "\n\n".join([
                    f"### 参考用例 {i+1}:\n{doc.page_content}"
                    for i, doc in enumerate(relevant_docs)
                ])
                logger.info(f"RAG 检索到 {len(relevant_docs)} 条参考用例")
            except Exception as e:
                logger.warning(f"RAG 检索失败，将不使用参考用例: {e}")

        # 构建 Prompt
        if rag_context:
            enhanced_prompt = f"""{TESTCASE_GENERATION_PROMPT}

## 参考历史用例（可作为风格参考）
{rag_context}

请注意参考上述用例的结构和风格，保持一致性。
"""
        else:
            enhanced_prompt = TESTCASE_GENERATION_PROMPT

        # 调用 LLM 生成
        chain = _build_chain(self.llm, enhanced_prompt)
        result = chain.invoke({"requirement": requirement, "count": count})

        # 解析 JSON 结果
        testcases = self._parse_json_result(result)

        # 补充元数据
        for i, tc in enumerate(testcases):
            if "id" not in tc:
                tc["id"] = f"TC{module[:2].upper() if module else 'GEN'}{i+1:03d}"
            if "module" not in tc:
                tc["module"] = module or "未分类"
            tc["source"] = "ai_generated"
            tc["requirement"] = requirement[:200]  # 保存需求摘要

        # 将新生成的用例存入 RAG 向量库
        if self.rag_service and testcases:
            try:
                self.rag_service.add_testcases(testcases)
                logger.info(f"已将 {len(testcases)} 个新用例存入 RAG 向量库")
            except Exception as e:
                logger.warning(f"存入向量库失败: {e}")

        return testcases

    def review_testcases(
        self,
        testcases: List[Dict],
    ) -> Dict[str, Any]:
        """
        评审测试用例，给出优化建议

        Returns:
            包含 scores 和 suggestions 的字典
        """
        logger.info(f"开始评审 {len(testcases)} 个测试用例")

        tc_text = json.dumps(testcases, ensure_ascii=False, indent=2)
        chain = _build_chain(self.llm, TESTCASE_REVIEW_PROMPT)
        result = chain.invoke({"testcases": tc_text})

        parsed = self._parse_json_result(result)

        # 如果解析失败，返回原始文本
        if not isinstance(parsed, dict):
            return {
                "scores": {},
                "suggestions": [str(parsed) if parsed else "评审失败，请重试"],
                "raw_result": result,
            }

        return parsed

    def rag_qa(self, question: str) -> str:
        """
        基于 RAG 向量库的问答（测试用例顾问）
        用于查询历史用例、获取测试建议等
        """
        if not self.rag_service:
            return "RAG 服务未初始化，请先构建向量库。"

        retriever = self.rag_service.get_retriever()
        relevant_docs = retriever.invoke(question)

        context = "\n\n".join([
            f"[用例 {doc.metadata.get('id', i+1)}] {doc.page_content}"
            for i, doc in enumerate(relevant_docs)
        ])

        chain = _build_chain(self.llm, RAG_RETRIEVAL_PROMPT)
        result = chain.invoke({"context": context, "question": question})

        return result

    def _parse_json_result(self, text: str) -> Any:
        """
        从 LLM 输出中解析 JSON
        LLM 可能返回带 ```json 标记或不带标记的内容
        """
        text = text.strip()

        # 方法1：直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 方法2：提取 ```json ... ``` 代码块
        pattern = r"```(?:json)?\s*([\s\S]*?)\s*```"
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                return json.loads(match.strip())
            except json.JSONDecodeError:
                continue

        # 方法3：提取 [...] 或 {...} 中最外层的 JSON
        for bracket in ["[", "{"]:
            close = "]" if bracket == "[" else "}"
            start = text.find(bracket)
            if start == -1:
                continue
            # 简单的括号匹配
            depth = 0
            in_string = False
            escape_char = False
            for i, ch in enumerate(text[start:], start=start):
                if escape_char:
                    escape_char = False
                    continue
                if ch == "\\" and in_string:
                    escape_char = True
                    continue
                if ch == '"':
                    in_string = not in_string
                elif not in_string:
                    if ch == bracket and bracket in ["[", "{"]:
                        depth += 1
                    elif ch == close:
                        depth -= 1
                        if depth == 0:
                            try:
                                return json.loads(text[start:i+1])
                            except json.JSONDecodeError:
                                break
        # 解析失败，返回原始文本
        logger.warning(f"JSON 解析失败，返回原始文本: {text[:100]}...")
        return {"raw": text}


class TestCaseAgent:
    """
    LangChain Agent 版本（进阶）
    支持多步推理、工具调用（如：生成→评审→优化 自动循环）
    """

    def __init__(self, llm: BaseLLM, rag_service=None):
        self.llm = llm
        self.rag_service = rag_service
        self.generator = TestCaseGenerator(llm, rag_service)

    def generate_with_self_refinement(
        self,
        requirement: str,
        count: int = 10,
        max_refine_rounds: int = 2,
    ) -> List[Dict[str, Any]]:
        """
        自优化生成：生成 → 评审 → 优化 → 再评审
        """
        # 第一轮生成
        testcases = self.generator.generate_testcases(requirement, count)

        for round_num in range(max_refine_rounds):
            logger.info(f"自优化轮次 {round_num + 1}/{max_refine_rounds}")

            # 评审
            review = self.generator.review_testcases(testcases)
            suggestions = review.get("suggestions", [])
            scores = review.get("scores", {})

            logger.info(f"评审分数: {scores}")

            # 如果分数都较高，提前结束
            if all(v >= 8 for v in scores.values()) if scores else False:
                logger.info("评审分数达标，提前结束优化")
                break

            # 根据建议优化（让 LLM 重新生成修复版）
            if suggestions:
                refine_prompt = f"""
以下是生成的测试用例：
{json.dumps(testcases, ensure_ascii=False, indent=2)}

评审建议如下：
{json.dumps(suggestions, ensure_ascii=False, indent=2)}

请根据评审建议，重新生成优化后的测试用例（保持 JSON 格式，数量不变）。
"""
                chain = _build_chain(self.llm, refine_prompt)
                result = chain.invoke({})
                optimized = self.generator._parse_json_result(result)
                if isinstance(optimized, list) and len(optimized) > 0:
                    testcases = optimized

        return testcases
