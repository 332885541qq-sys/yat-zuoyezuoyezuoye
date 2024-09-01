"""诊断脚本：检查 MySQL、Neo4j、ChromaDB 的数据状态"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from config import config

print("=" * 60)
print("数据层诊断")
print("=" * 60)

# ==================== 1. MySQL 诊断 ====================
print("\n[1/3] MySQL 诊断")
print("-" * 40)
try:
    import pymysql
    conn = pymysql.connect(**config.MYSQL_CONFIG)
    cur = conn.cursor()

    # 检查 mall 数据库的表
    cur.execute("SHOW TABLES")
    tables = [t[0] for t in cur.fetchall()]
    print(f"mall 数据库的表：{tables if tables else '（空，没有任何表）'}")

    # 检查关键表
    for tbl in ['spu_info', 'sku_info', 'entity_mapping', 'base_category1', 'base_trademark']:
        if tbl in tables:
            cur.execute(f"SELECT COUNT(*) FROM {tbl}")
            cnt = cur.fetchone()[0]
            print(f"  - {tbl}: {cnt} 条记录")
        else:
            print(f"  - {tbl}: ❌ 表不存在")

    # 如果 spu_info 有数据，看看内容
    if 'spu_info' in tables:
        cur.execute("SELECT id, spu_name FROM spu_info LIMIT 5")
        rows = cur.fetchall()
        if rows:
            print(f"  spu_info 示例数据：{rows}")
        else:
            print("  spu_info 表为空")

    conn.close()
    print("MySQL 连接：✅ 正常")
except Exception as e:
    print(f"MySQL 连接：❌ 失败 - {e}")

# ==================== 2. Neo4j 诊断 ====================
print("\n[2/3] Neo4j 诊断")
print("-" * 40)
try:
    from neo4j import GraphDatabase
    driver = GraphDatabase.driver(
        uri=config.NEO4J_CONFIG["uri"],
        auth=(config.NEO4J_CONFIG["user"], config.NEO4J_CONFIG["password"])
    )
    driver.verify_connectivity()
    print("Neo4j 连接：✅ 正常")

    # 检查节点
    for label in ['SPU', 'SKU', 'Category1', 'Trademark', 'Attr']:
        records, _, _ = driver.execute_query(f"MATCH (n:{label}) RETURN count(n) AS cnt")
        cnt = records[0]['cnt'] if records else 0
        print(f"  - {label} 节点：{cnt} 个")

    # 检查关系
    records, _, _ = driver.execute_query("MATCH ()-[r]->() RETURN count(r) AS cnt")
    cnt = records[0]['cnt'] if records else 0
    print(f"  - 关系总数：{cnt} 条")

    driver.close()
except Exception as e:
    print(f"Neo4j 连接：❌ 失败 - {e}")

# ==================== 3. ChromaDB 诊断 ====================
print("\n[3/3] ChromaDB 诊断")
print("-" * 40)
try:
    import chromadb
    client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))
    collections = client.list_collections()
    print(f"ChromaDB 连接：✅ 正常")
    print(f"  集合数量：{len(collections)}")
    for col in collections:
        count = col.count()
        print(f"  - {col.name}: {count} 条记录")
    if not collections:
        print("  （空，没有任何集合）")
except Exception as e:
    print(f"ChromaDB 连接：❌ 失败 - {e}")

print("\n" + "=" * 60)
print("诊断完成")
print("=" * 60)
