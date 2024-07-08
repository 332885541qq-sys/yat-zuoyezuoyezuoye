"""
Ollama LLM 与 Embedding 模型封装
支持本地 Ollama 部署的 LLM 和 Embedding 模型
兼容 langchain-community 和 langchain-ollama 两种包结构
"""

import logging
from typing import List, Optional, Dict, Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseLLM

# 兼容导入 Ollama LLM（尝试多种导入路径）
try:
    # langchain-ollama 包（推荐，LangChain 0.3+）
    from langchain_ollama import OllamaLLM, OllamaEmbeddings
    logger = logging.getLogger(__name__)
    logger.info("使用 langchain-ollama 导入 OllamaLLM / OllamaEmbeddings")
except ImportError:
    # langchain-community 旧版
    from langchain_community.llms import Ollama as OllamaLLM
    from langchain_community.embeddings import OllamaEmbeddings
    logger = logging.getLogger(__name__)
    logger.warning("使用 langchain-community 导入 Ollama（建议升级到 langchain-ollama）")

# Embedding 模型：优先用 sentence-transformers
from langchain_huggingface import HuggingFaceEmbeddings

from config.settings import settings

logger = logging.getLogger(__name__)


class OllamaModelManager:
    """Ollama 模型管理器 - 单例模式"""

    _llm_instance: Optional[OllamaLLM] = None
    _embeddings_instance: Optional[Embeddings] = None

    @classmethod
    def get_llm(
        cls,
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> OllamaLLM:
        """获取 Ollama LLM 实例（单例）"""
        if cls._llm_instance is None:
            logger.info(f"初始化 Ollama LLM: {settings.OLLAMA_LLM_MODEL}")
            params = {
                "base_url": settings.OLLAMA_BASE_URL,
                "model": settings.OLLAMA_LLM_MODEL,
                "temperature": temperature,
                "timeout": 120,  # 设置120秒超时
                **kwargs,
            }
            # 限制最大生成token数，避免模型生成过长内容导致超时
            if max_tokens:
                params["num_predict"] = max_tokens
            else:
                params["num_predict"] = 2048  # 默认限制2048个token
            cls._llm_instance = OllamaLLM(**params)
        return cls._llm_instance

    @classmethod
    def get_embeddings(
        cls,
        use_ollama: bool = False,
        **kwargs
    ) -> Embeddings:
        """
        获取 Embedding 模型
        use_ollama=True: 使用 Ollama 的 nomic-embed-text（需要提前 pull）
        use_ollama=False: 使用 sentence-transformers（默认，更稳定）
        """
        if cls._embeddings_instance is None:
            if use_ollama:
                logger.info(f"初始化 Ollama Embeddings: {settings.OLLAMA_EMBED_MODEL}")
                cls._embeddings_instance = OllamaEmbeddings(
                    base_url=settings.OLLAMA_BASE_URL,
                    model=settings.OLLAMA_EMBED_MODEL,
                )
            else:
                logger.info(f"初始化 HuggingFace Embeddings: {settings.EMBEDDING_MODEL}")
                cls._embeddings_instance = HuggingFaceEmbeddings(
                    model_name=settings.EMBEDDING_MODEL,
                    cache_folder="./data/models",
                    encode_kwargs={"normalize_embeddings": True},
                )
        return cls._embeddings_instance

    @classmethod
    def reset(cls):
        """重置所有模型实例（切换模型时使用）"""
        cls._llm_instance = None
        cls._embeddings_instance = None
        logger.info("所有模型实例已重置")


# ==================== Prompt 模板 ====================

SYSTEM_PROMPT_TESTCASE_GEN = """你是一个专业的软件测试工程师，擅长编写高质量的测试用例。
你的任务是根据用户提供的需求描述，生成结构化的测试用例。
每个测试用例应包含：用例编号、用例标题、前置条件、测试步骤、预期结果、优先级。
"""

# Few-shot 示例（帮助小模型理解预期输出格式）
FEW_SHOT_EXAMPLES = """
## 示例（参考格式）

需求：登录功能
生成的测试用例示例：
[
  {
    "id": "TC001",
    "title": "正常登录",
    "module": "登录",
    "preconditions": "用户已注册，账号密码正确",
    "steps": ["打开登录页", "输入正确账号密码", "点击登录按钮"],
    "expected": "登录成功，跳转到首页",
    "priority": "P0",
    "type": "功能"
  },
  {
    "id": "TC002",
    "title": "密码错误提示",
    "module": "登录",
    "preconditions": "用户已注册",
    "steps": ["打开登录页", "输入正确账号+错误密码", "点击登录按钮"],
    "expected": "提示“用户名或密码错误”",
    "priority": "P0",
    "type": "异常"
  }
]
"""

TESTCASE_GENERATION_PROMPT = """你是一个专业测试工程师。请根据需求生成测试用例。

## 当前需求
{requirement}

## 生成要求
1. 生成 {count} 个测试用例
2. 覆盖：正常流程、异常流程、边界条件
3. 优先级：P0（高）、P1（中）、P2（低）
4. 用例类型：功能、异常、边界

## 输出格式（严格遵守）
输出纯净的 JSON 数组，不要包含 ```json``` 标记，不要输出任何其他文字。
格式：
[
  {{"id":"TC001","title":"...","module":"...","preconditions":"...","steps":["..."],"expected":"...","priority":"P0","type":"功能"}},
  ...
]
"""

RAG_RETRIEVAL_PROMPT = """你是一个测试用例顾问。根据以下检索到的历史测试用例，回答用户的问题或提供建议。

## 检索到的相关测试用例
{context}

## 用户问题
{question}

请基于检索到的测试用例内容，给出专业、实用的回答。如果需要生成新的测试用例，请参考已有用例的风格和结构。
"""

TESTCASE_REVIEW_PROMPT = """请对以下测试用例进行评审，给出优化建议。

## 测试用例
{testcases}

请从以下维度进行评审：
1. 覆盖率：是否覆盖所有关键场景
2. 清晰度：步骤是否清晰可执行
3. 可验证性：预期结果是否明确可验证
4. 完整性：是否缺少必要的测试用例
5. 冗余度：是否存在重复或冗余的用例

输出格式：JSON，包含 scores（各维度评分）和 suggestions（优化建议列表）。
"""


def get_llm_chain(llm: BaseLLM, prompt_template: str):
    """创建 LLM Chain"""
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import StrOutputParser

    prompt = ChatPromptTemplate.from_template(prompt_template)
    chain = prompt | llm | StrOutputParser()
    return chain
