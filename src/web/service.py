import sys
from pathlib import Path

# 将项目根目录加入sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from config import config


class ChatService:
    def __init__(self):
        # 尝试初始化各组件，失败则置为 None，避免服务崩溃
        self.neo4j_driver = None
        self.mysql_repo = None
        self.chroma_repo = None

        try:
            from neo4j import GraphDatabase
            self.neo4j_driver = GraphDatabase.driver(
                uri=config.NEO4J_CONFIG["uri"],
                auth=(config.NEO4J_CONFIG["user"], config.NEO4J_CONFIG["password"])
            )
            print("Neo4j 连接成功")
        except Exception as e:
            print(f"[警告] Neo4j 初始化失败：{e}")

        try:
            from repository.mysql_repository import MySQLRepository
            self.mysql_repo = MySQLRepository()
            print("MySQL 连接成功")
        except Exception as e:
            print(f"[警告] MySQL 初始化失败：{e}")

        try:
            from repository.chroma_repository import ChromaRepository
            self.chroma_repo = ChromaRepository()
            print("ChromaDB 连接成功")
        except Exception as e:
            print(f"[警告] ChromaDB 初始化失败：{e}")

    def init_synonym_and_embedding(self):
        """初始化同义词表和向量数据库"""
        if not self.mysql_repo or not self.chroma_repo:
            print("MySQL 或 ChromaDB 未初始化，跳过")
            return
        try:
            spu_names, spu_ids = self.mysql_repo.get_all_spus()
            for spu_name in spu_names:
                self.mysql_repo.add_synonym('spu_name', spu_name, spu_name, 0, 1)
            self.chroma_repo.add_std_names('spu_name', spu_names, spu_ids)
            print(f"初始化完成：{len(spu_names)} 条商品数据")
        except Exception as e:
            print(f"初始化同义词/向量库失败：{e}")

    # 实现实体对齐逻辑
    def entity_alignment(self, entity_type, entity):
        # 1. 查 MySQL 同义词表
        if self.mysql_repo:
            try:
                std_name = self.mysql_repo.get_std_name_by_synonym(entity_type, entity)
                if std_name:
                    print(f"命中同义词表，结果：{std_name}")
                    return std_name
            except Exception as e:
                print(f"MySQL 查询失败：{e}")

        # 2. 查 ChromaDB 向量库
        if self.chroma_repo:
            try:
                std_name, distance = self.chroma_repo.get_std_name_by_synonym(entity_type, entity)
                print(f"查询向量数据库，结果：{std_name}，距离：{distance}")
                if distance < 0.5 and self.mysql_repo:
                    try:
                        self.mysql_repo.add_synonym(entity_type, std_name, entity, distance, 1)
                    except Exception:
                        pass
                    return std_name
                elif self.mysql_repo:
                    try:
                        self.mysql_repo.add_synonym(entity_type, std_name, entity, distance, 0)
                    except Exception:
                        pass
            except Exception as e:
                print(f"ChromaDB 查询失败：{e}")

        return None

    def chat(self, question: str) -> str:
        """对话接口，多级降级：Neo4j 查询 → 实体对齐 → 直接返回问题"""
        try:
            # 尝试实体对齐
            std_name = self.entity_alignment('spu_name', question)
            if not std_name:
                # 没有实体对齐结果，用原问题作为标准名尝试
                std_name = question

            # 尝试查 Neo4j
            if self.neo4j_driver:
                try:
                    cypher = """
                        MATCH (spu:SPU{spu_name:$spu_name})<-[:Belong]-(sku:SKU)
                        RETURN sku.sku_name AS sku_name
                    """
                    records, _, _ = self.neo4j_driver.execute_query(
                        cypher, parameters_={'spu_name': std_name}
                    )
                    if len(records) > 0:
                        res = [record.data()['sku_name'] for record in records]
                        return f"{std_name}有\n" + "\n".join(res)
                except Exception as e:
                    print(f"Neo4j 查询失败：{e}")

            # 都失败了，降级回复
            return f"已收到你的问题：{question}\n（提示：请确保 MySQL、ChromaDB、Neo4j 都已初始化并同步了数据）"
        except Exception as e:
            print(f"chat 函数异常：{e}")
            return f"处理你的问题时发生异常：{question}"


if __name__ == '__main__':
    service = ChatService()
    print(service.chat("小米12S Ultra都有哪些版本？"))
