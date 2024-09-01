"""
完整数据初始化脚本
1. 创建 MySQL 商品表 + 插入小米测试数据
2. 同步 MySQL → Neo4j
3. 同步 MySQL → ChromaDB + entity_mapping
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from config import config

# ==================== 第1步：创建 MySQL 表 + 测试数据 ====================
print("=" * 60)
print("[1/3] 创建 MySQL 商品表 + 插入小米测试数据")
print("=" * 60)

import pymysql

conn = pymysql.connect(**config.MYSQL_CONFIG)
cur = conn.cursor()

# 建表 SQL
table_sqls = [
    """CREATE TABLE IF NOT EXISTS `base_category1` (
        `id` int NOT NULL,
        `name` varchar(255) DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE IF NOT EXISTS `base_category2` (
        `id` int NOT NULL,
        `name` varchar(255) DEFAULT NULL,
        `category1_id` int DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE IF NOT EXISTS `base_category3` (
        `id` int NOT NULL,
        `name` varchar(255) DEFAULT NULL,
        `category2_id` int DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE IF NOT EXISTS `base_trademark` (
        `id` int NOT NULL,
        `tm_name` varchar(255) DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE IF NOT EXISTS `spu_info` (
        `id` int NOT NULL,
        `spu_name` varchar(255) DEFAULT NULL,
        `category3_id` int DEFAULT NULL,
        `tm_id` int DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE IF NOT EXISTS `sku_info` (
        `id` int NOT NULL,
        `spu_id` int DEFAULT NULL,
        `sku_name` varchar(255) DEFAULT NULL,
        `price` decimal(10,2) DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE IF NOT EXISTS `sku_attr_value` (
        `id` int NOT NULL AUTO_INCREMENT,
        `sku_id` int DEFAULT NULL,
        `attr_name` varchar(255) DEFAULT NULL,
        `value_name` varchar(255) DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE IF NOT EXISTS `sku_sale_attr_value` (
        `id` int NOT NULL AUTO_INCREMENT,
        `sku_id` int DEFAULT NULL,
        `sale_attr_name` varchar(255) DEFAULT NULL,
        `sale_attr_value_name` varchar(255) DEFAULT NULL,
        PRIMARY KEY (`id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]

for sql in table_sqls:
    cur.execute(sql)
conn.commit()
print("✅ 表结构创建完成")

# 插入测试数据
# 先清空旧数据（按依赖顺序）
for tbl in ['sku_sale_attr_value', 'sku_attr_value', 'sku_info', 'spu_info',
            'base_trademark', 'base_category3', 'base_category2', 'base_category1']:
    cur.execute(f"DELETE FROM {tbl}")
conn.commit()

# 分类
cur.execute("INSERT INTO base_category1 (id, name) VALUES (1, '手机')")
cur.execute("INSERT INTO base_category2 (id, name, category1_id) VALUES (1, '手机通讯', 1)")
cur.execute("INSERT INTO base_category3 (id, name, category2_id) VALUES (1, '手机', 1)")

# 品牌
cur.execute("INSERT INTO base_trademark (id, tm_name) VALUES (1, '小米')")

# SPU（标准商品单元）
cur.execute("INSERT INTO spu_info (id, spu_name, category3_id, tm_id) VALUES (1, '小米12S Ultra', 1, 1)")
cur.execute("INSERT INTO spu_info (id, spu_name, category3_id, tm_id) VALUES (2, '小米13', 1, 1)")
cur.execute("INSERT INTO spu_info (id, spu_name, category3_id, tm_id) VALUES (3, '小米14', 1, 1)")

# SKU（单品）
skus = [
    (1, 1, '小米12S Ultra 骁龙8+旗舰处理器 8GB+128GB 冷杉绿', 5999.00),
    (2, 1, '小米12S Ultra 骁龙8+旗舰处理器 12GB+256GB 黑色', 6999.00),
    (3, 1, '小米12S Ultra 骁龙8+旗舰处理器 12GB+512GB 白色', 7999.00),
    (4, 2, '小米13 骁龙8Gen2 8GB+128GB 黑色', 3999.00),
    (5, 2, '小米13 骁龙8Gen2 12GB+256GB 白色', 4999.00),
    (6, 3, '小米14 骁龙8Gen3 16GB+512GB 黑色', 4999.00),
]
for sku in skus:
    cur.execute("INSERT INTO sku_info (id, spu_id, sku_name, price) VALUES (%s, %s, %s, %s)", sku)

# 平台属性
attrs = [
    (1, 'CPU型号', '骁龙8+'),
    (1, '屏幕尺寸', '6.73英寸'),
    (1, '充电功率', '67W'),
    (2, 'CPU型号', '骁龙8+'),
    (2, '屏幕尺寸', '6.73英寸'),
    (2, '充电功率', '67W'),
    (3, 'CPU型号', '骁龙8+'),
    (3, '屏幕尺寸', '6.73英寸'),
    (3, '充电功率', '67W'),
    (4, 'CPU型号', '骁龙8Gen2'),
    (4, '屏幕尺寸', '6.36英寸'),
    (5, 'CPU型号', '骁龙8Gen2'),
    (5, '屏幕尺寸', '6.36英寸'),
    (6, 'CPU型号', '骁龙8Gen3'),
    (6, '屏幕尺寸', '6.36英寸'),
]
for attr in attrs:
    cur.execute("INSERT INTO sku_attr_value (sku_id, attr_name, value_name) VALUES (%s, %s, %s)", attr)

# 销售属性
sale_attrs = [
    (1, '版本', '8GB+128GB'),
    (1, '颜色', '冷杉绿'),
    (2, '版本', '12GB+256GB'),
    (2, '颜色', '黑色'),
    (3, '版本', '12GB+512GB'),
    (3, '颜色', '白色'),
    (4, '版本', '8GB+128GB'),
    (4, '颜色', '黑色'),
    (5, '版本', '12GB+256GB'),
    (5, '颜色', '白色'),
    (6, '版本', '16GB+512GB'),
    (6, '颜色', '黑色'),
]
for sa in sale_attrs:
    cur.execute("INSERT INTO sku_sale_attr_value (sku_id, sale_attr_name, sale_attr_value_name) VALUES (%s, %s, %s)", sa)

conn.commit()
print("✅ 小米测试数据插入完成（3个SPU + 6个SKU + 15条平台属性 + 12条销售属性）")

# 验证
cur.execute("SELECT COUNT(*) FROM spu_info")
print(f"   spu_info: {cur.fetchone()[0]} 条")
cur.execute("SELECT COUNT(*) FROM sku_info")
print(f"   sku_info: {cur.fetchone()[0]} 条")
conn.close()

# ==================== 第2步：同步 MySQL → Neo4j ====================
print("\n" + "=" * 60)
print("[2/3] 同步 MySQL 数据到 Neo4j")
print("=" * 60)

from neo4j import GraphDatabase
from pymysql.cursors import DictCursor

conn = pymysql.connect(**config.MYSQL_CONFIG)
cur = conn.cursor(cursor=DictCursor)

# 查询商品基础信息
cur.execute("""
    select ski.id sku_id, ski.sku_name, ski.price,
           spi.spu_name, spi.id spu_id,
           bc3.name category3_name, bc2.name category2_name, bc1.name category1_name,
           bt.tm_name trademark_name
    from sku_info ski
        left join spu_info spi on ski.spu_id = spi.id
        left join base_category3 bc3 on spi.category3_id = bc3.id
        left join base_category2 bc2 on bc3.category2_id = bc2.id
        left join base_category1 bc1 on bc2.category1_id = bc1.id
        left join base_trademark bt on spi.tm_id = bt.id
""")
sku_base_info = cur.fetchall()

# 查询属性信息
cur.execute("""
    select sku_id, attr_name, value_name attr_value
    from sku_attr_value
    union all
    select sku_id, sale_attr_name, sale_attr_value_name
    from sku_sale_attr_value
""")
sku_attr_info = cur.fetchall()
conn.close()

driver = GraphDatabase.driver(
    uri=config.NEO4J_CONFIG["uri"],
    auth=(config.NEO4J_CONFIG["user"], config.NEO4J_CONFIG["password"])
)

# 先清空旧数据
driver.execute_query("MATCH (n) DETACH DELETE n")
print("✅ Neo4j 旧数据已清空")

# 写入商品基础信息
for sku in sku_base_info:
    driver.execute_query("""
        MERGE (sku:SKU{sku_id:$sku_id, sku_name:$sku_name, price:$price})
        MERGE (spu:SPU{spu_name:$spu_name, spu_id:$spu_id})
        MERGE (cate3:Category3{category3_name:$category3_name})
        MERGE (cate2:Category2{category2_name:$category2_name})
        MERGE (cate1:Category1{category1_name:$category1_name})
        MERGE (tm:Trademark{trademark_name:$trademark_name})
        MERGE (sku)-[:Belong]->(spu)
        MERGE (spu)-[:Belong]->(cate3)
        MERGE (cate3)-[:Belong]->(cate2)
        MERGE (cate2)-[:Belong]->(cate1)
        MERGE (spu)-[:Belong]->(tm)
    """, parameters_=sku)

# 写入属性信息
for attr in sku_attr_info:
    driver.execute_query("""
        MATCH (sku:SKU{sku_id:$sku_id})
        MERGE (attr:Attr{attr_name:$attr_name, attr_value:$attr_value})
        MERGE (sku)-[:Have]->(attr)
    """, parameters_=attr)

driver.close()
print(f"✅ Neo4j 同步完成：{len(sku_base_info)} 个SKU + {len(sku_attr_info)} 条属性")

# ==================== 第3步：同步 MySQL → ChromaDB + entity_mapping ====================
print("\n" + "=" * 60)
print("[3/3] 同步 MySQL 数据到 ChromaDB + entity_mapping")
print("=" * 60)

import chromadb
from sentence_transformers import SentenceTransformer

# 使用 sentence-transformers 自动下载中文模型
print("正在加载 embedding 模型（首次会自动下载）...")
try:
    embed_model = SentenceTransformer("BAAI/bge-small-zh-v1.5")
    print("✅ 模型加载成功：BAAI/bge-small-zh-v1.5")
except Exception as e:
    print(f"bge-small-zh 加载失败，改用默认模型：{e}")
    embed_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    print("✅ 模型加载成功：all-MiniLM-L6-v2")

# 初始化 ChromaDB
client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))

# 删除旧集合
try:
    client.delete_collection("spu_name")
except Exception:
    pass

collection = client.get_or_create_collection(
    "spu_name",
    embedding_function=None,  # 手动 embed
)

# 获取所有 SPU
conn = pymysql.connect(**config.MYSQL_CONFIG)
cur = conn.cursor(cursor=DictCursor)
cur.execute("SELECT id, spu_name FROM spu_info")
spus = cur.fetchall()

# 插入 entity_mapping
for spu in spus:
    cur.execute(
        "INSERT IGNORE INTO entity_mapping (entity_type, std_name, synonym, distance, is_reviewed) VALUES (%s, %s, %s, %s, %s)",
        ('spu_name', spu['spu_name'], spu['spu_name'], 0, 1)
    )
conn.commit()
print(f"✅ entity_mapping 表：{len(spus)} 条标准词")

# 插入 ChromaDB
spu_names = [spu['spu_name'] for spu in spus]
spu_ids = [str(spu['id']) for spu in spus]
embeddings = embed_model.encode(spu_names, normalize_embeddings=True).tolist()

collection.add(
    documents=spu_names,
    ids=spu_ids,
    embeddings=embeddings,
)
print(f"✅ ChromaDB：{len(spus)} 条向量数据")
conn.close()

# ==================== 验证 ====================
print("\n" + "=" * 60)
print("验证查询")
print("=" * 60)

# 测试 entity_mapping
conn = pymysql.connect(**config.MYSQL_CONFIG)
cur = conn.cursor()
cur.execute("SELECT std_name FROM entity_mapping WHERE synonym='小米12S Ultra' AND is_reviewed=1")
result = cur.fetchone()
print(f"MySQL 同义词查询 '小米12S Ultra' → {result[0] if result else '未找到'}")
conn.close()

# 测试 Neo4j
driver = GraphDatabase.driver(
    uri=config.NEO4J_CONFIG["uri"],
    auth=(config.NEO4J_CONFIG["user"], config.NEO4J_CONFIG["password"])
)
records, _, _ = driver.execute_query("""
    MATCH (spu:SPU{spu_name:'小米12S Ultra'})<-[:Belong]-(sku:SKU)
    RETURN sku.sku_name AS sku_name
""")
print(f"Neo4j 查询 '小米12S Ultra' 的单品：")
for r in records:
    print(f"  - {r['sku_name']}")
driver.close()

# 测试 ChromaDB
result = collection.query(query_texts=["小米12"], n_results=3)
print(f"ChromaDB 向量查询 '小米12' → {result['documents'][0]}")

print("\n" + "=" * 60)
print("🎉 全部初始化完成！现在可以重启后端测试了")
print("=" * 60)
