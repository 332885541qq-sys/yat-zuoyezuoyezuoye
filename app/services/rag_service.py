"""
RAG 知识库服务
基于 Chroma/Faiss 向量数据库，实现测试用例的存储与检索
"""

import logging
import json
import uuid
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 兼容导入 Chroma（langchain-chroma 包 或 langchain_community）
try:
    from langchain_chroma import Chroma
except ImportError:
    from langchain_community.vectorstores import Chroma

# 兼容导入 FAISS
try:
    from langchain_community.vectorstores import FAISS
except ImportError:
    from langchain.vectorstores import FAISS

from config.settings import settings

logger = logging.getLogger(__name__)


class TestCaseVectorStore:
    """测试用例向量库管理器"""

    def __init__(
        self,
        embeddings: Embeddings,
        use_faiss: bool = False,
    ):
        self.embeddings = embeddings
        self.use_faiss = use_faiss
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", "。", "；", " ", ""],
        )

        if use_faiss:
            self._init_faiss()
        else:
            self._init_chroma()

    def _init_chroma(self):
        """初始化 Chroma 向量数据库"""
        persist_dir = Path(settings.CHROMA_PERSIST_DIR)
        persist_dir.mkdir(parents=True, exist_ok=True)

        self.vectorstore = Chroma(
            collection_name=settings.COLLECTION_NAME,
            embedding_function=self.embeddings,
            persist_directory=str(persist_dir),
        )
        logger.info(f"Chroma 向量库初始化完成: {persist_dir}")

    def _init_faiss(self):
        """初始化 FAISS 向量数据库"""
        index_dir = Path(settings.FAISS_INDEX_DIR)
        index_path = index_dir / "index.faiss"

        if index_path.exists():
            self.vectorstore = FAISS.load_local(
                str(index_dir),
                self.embeddings,
                allow_dangerous_deserialization=True,
            )
            logger.info(f"FAISS 向量库加载完成: {index_dir}")
        else:
            index_dir.mkdir(parents=True, exist_ok=True)
            # 创建一个空的 FAISS 索引（首次运行时）
            self.vectorstore = None
            logger.info("FAISS 向量库将在首次添加文档时创建")

    def _docs_to_testcase_chunks(self, testcases: List[Dict]) -> List[Document]:
        """
        将测试用例字典列表转换为 LangChain Document 列表
        每个测试用例作为一个独立文档，便于精确检索
        """
        documents = []
        for tc in testcases:
            # 构建文档内容（将测试用例结构化信息拼接为文本）
            content_parts = [
                f"模块: {tc.get('module', '未分类')}",
                f"用例标题: {tc.get('title', '')}",
                f"优先级: {tc.get('priority', 'P1')}",
                f"类型: {tc.get('type', '功能')}",
            ]

            steps = tc.get('steps', [])
            if isinstance(steps, list):
                steps_text = "\n".join([f"  步骤{i+1}: {s}" for i, s in enumerate(steps)])
            else:
                steps_text = str(steps)
            content_parts.append(f"测试步骤:\n{steps_text}")

            content_parts.append(f"预期结果: {tc.get('expected', '')}")
            content_parts.append(f"前置条件: {tc.get('preconditions', '')}")

            content = "\n".join(content_parts)

            # Metadata 用于过滤和展示
            metadata = {
                "id": tc.get("id", str(uuid.uuid4())),
                "title": tc.get("title", ""),
                "module": tc.get("module", "未分类"),
                "priority": tc.get("priority", "P1"),
                "type": tc.get("type", "功能"),
                "tags": ",".join(tc.get("tags", [])),
                "source": tc.get("source", "manual"),
            }

            documents.append(Document(page_content=content, metadata=metadata))

        return documents

    def add_testcases(self, testcases: List[Dict]) -> List[str]:
        """
        添加测试用例到向量库
        返回添加的文档 ID 列表
        """
        documents = self._docs_to_testcase_chunks(testcases)

        if self.use_faiss:
            if self.vectorstore is None:
                self.vectorstore = FAISS.from_documents(documents, self.embeddings)
            else:
                self.vectorstore.add_documents(documents)
            # 持久化
            self.vectorstore.save_local(settings.FAISS_INDEX_DIR)
            # FAISS 不返回 ID，用占位符
            ids = [doc.metadata.get("id", str(uuid.uuid4())) for doc in documents]
        else:
            ids = self.vectorstore.add_documents(documents)

        logger.info(f"已添加 {len(documents)} 个测试用例到向量库")
        return ids

    def add_documents_from_file(self, file_path: str) -> int:
        """
        从文件（JSON/TXT/MD）导入测试用例
        返回添加的文档数量
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        testcases = []
        if path.suffix == ".json":
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                testcases = data if isinstance(data, list) else data.get("testcases", [])
        elif path.suffix in (".txt", ".md"):
            # 按行或按段落拆分
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            # 简单解析：每个用例之间用空行分隔
            blocks = content.split("\n\n")
            for i, block in enumerate(blocks):
                if block.strip():
                    testcases.append({
                        "id": f"imported_{i:03d}",
                        "title": block.split("\n")[0][:50],
                        "module": "导入",
                        "steps": [block],
                        "expected": "",
                        "priority": "P1",
                        "type": "功能",
                        "source": f"file:{path.name}",
                    })

        if testcases:
            self.add_testcases(testcases)
        return len(testcases)

    def similarity_search(
        self,
        query: str,
        k: int = None,
        filter_metadata: Optional[Dict] = None,
    ) -> List[Document]:
        """
        相似度检索
        k: 返回 top-k 个结果
        filter_metadata: 元数据过滤（仅 Chroma 支持）
        """
        k = k or settings.TOP_K_RETRIEVAL

        if filter_metadata and not self.use_faiss:
            results = self.vectorstore.similarity_search(
                query, k=k, filter=filter_metadata
            )
        else:
            results = self.vectorstore.similarity_search(query, k=k)

        logger.info(f"检索到 {len(results)} 个相关测试用例")
        return results

    def similarity_search_with_score(
        self,
        query: str,
        k: int = None,
    ) -> List[Tuple[Document, float]]:
        """带相似度分数的检索"""
        k = k or settings.TOP_K_RETRIEVAL
        return self.vectorstore.similarity_search_with_score(query, k=k)

    def delete_by_ids(self, ids: List[str]) -> bool:
        """根据 ID 删除向量库中的文档"""
        if self.use_faiss:
            logger.warning("FAISS 不支持按 ID 删除，请重建索引")
            return False
        self.vectorstore.delete(ids)
        return True

    def get_retriever(self, k: int = None):
        """获取 LangChain Retriever（用于 RAG Chain）"""
        k = k or settings.TOP_K_RETRIEVAL
        return self.vectorstore.as_retriever(search_kwargs={"k": k})

    def get_collection_stats(self) -> Dict:
        """获取向量库统计信息"""
        if self.use_faiss:
            if self.vectorstore:
                return {
                    "type": "FAISS",
                    "document_count": len(self.vectorstore.index_to_docstore_id),
                }
            return {"type": "FAISS", "document_count": 0}
        else:
            collection = self.vectorstore._collection
            return {
                "type": "Chroma",
                "document_count": collection.count(),
                "collection_name": settings.COLLECTION_NAME,
            }
