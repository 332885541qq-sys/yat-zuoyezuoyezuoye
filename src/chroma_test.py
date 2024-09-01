"""
ChromaDB 向量数据库使用示例
文档：https://docs.trychroma.com/docs/overview/getting-started
embedding 模型参考：https://docs.trychroma.com/docs/embeddings/embedding-functions
"""
import chromadb

# ==================== 1. 创建客户端 ====================
# 默认为 in-memory 模式，程序退出后数据会丢失
chroma_client = chromadb.Client()

# ==================== 2. 创建或获取集合（Collection） ====================
# 集合用于存储文档、嵌入向量和元数据
# 切换为中文友好的 embedding 模型（使用 HuggingFace 的 BAAI/bge-small-zh-v1.5）
# 参考：https://docs.trychroma.com/docs/embeddings/embedding-functions
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

embedding_function = SentenceTransformerEmbeddingFunction(model_name="BAAI/bge-small-zh-v1.5")

collection = chroma_client.create_collection(
    name="my_collection",
    embedding_function=embedding_function,
)

# ==================== 3. 添加文档 ====================
# Chroma 会自动为文本生成嵌入（使用上面指定的 embedding model）
# 推荐使用 upsert 而非 add，防止重复插入相同 ID
collection.upsert(
    ids=["id1", "id2"],
    documents=[
        "这是一个关于菠萝的文档",
        "这是一个关于橙子的文档",
    ]
)

# ==================== 4. 查询相似内容 ====================
results = collection.query(
    query_texts=["这是一个关于夏威夷的查询文档"],  # Chroma will embed this for you
    n_results=2,  # how many results to return
)
print(results)
