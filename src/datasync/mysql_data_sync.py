"""
MySQL -> Neo4j 数据同步模块
读取 MySQL 中的 SKU 数据，写入 Neo4j 图数据库
"""
import pymysql
from pymysql.cursors import DictCursor
import sys
from pathlib import Path

# 将项目根目录加入 sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import MYSQL_CONFIG, NEO4J_CONFIG
from neo4j import GraphDatabase


def read_sku_base_info(cursor):
    """查询单品、商品、品牌、三级分类、二级分类、一级分类"""
    cursor.execute("""
        select ski.id     sku_id,
               ski.sku_name,
               spi.spu_name,
               bc3.name   category3_name,
               bc2.name   category2_name,
               bc1.name   category1_name,
               bt.tm_name trademark_name
        from sku_info ski
                 left join spu_info spi on ski.spu_id = spi.id
                 left join base_category3 bc3 on spi.category3_id = bc3.id
                 left join base_category2 bc2 on bc3.category2_id = bc2.id
                 left join base_category1 bc1 on bc2.category1_id = bc1.id
                 left join base_trademark bt on spi.tm_id = bt.id
    """)
    return cursor.fetchall()


def read_sku_attr_info(cursor):
    """查询 SKU 属性信息（平台属性 + 销售属性）"""
    cursor.execute("""
        select sku_id,
               attr_name,
               value_name attr_value
        from sku_attr_value
        union all
        select sku_id,
               sale_attr_name,
               sale_attr_value_name
        from sku_sale_attr_value
    """)
    return cursor.fetchall()


def write_sku_base_info(driver, sku_base_info):
    """将 SKU 基础信息写入 Neo4j"""
    for sku in sku_base_info:
        # {'sku_id': 1,
        #  'sku_name': '小米12S Ultra ...',
        #  'spu_name': '小米12S Ultra',
        #  'category3_name': '手机',
        #  'category2_name': '手机通讯',
        #  'category1_name': '手机',
        #  'trademark_name': 'Redmi'}
        driver.execute_query("""
            MERGE (sku:SKU {sku_id: $sku_id, sku_name: $sku_name})
            MERGE (spu:SPU {spu_name: $spu_name})
            MERGE (cate3:Category3 {category3_name: $category3_name})
            MERGE (cate2:Category2 {category2_name: $category2_name})
            MERGE (cate1:Category1 {category1_name: $category1_name})
            MERGE (tm:Trademark {trademark_name: $trademark_name})
            MERGE (sku)-[:Belong]->(spu)
            MERGE (spu)-[:Belong]->(cate3)
            MERGE (cate3)-[:Belong]->(cate2)
            MERGE (cate2)-[:Belong]->(cate1)
            MERGE (spu)-[:Belong]->(tm)
        """, parameters_=sku)


def write_sku_attr_info(driver, sku_attr_info):
    """将 SKU 属性信息写入 Neo4j"""
    for attr in sku_attr_info:
        # {'sku_id': 1,
        #  'attr_name': '手机一级1',
        #  'attr_value': '安卓手机'}
        driver.execute_query("""
            MATCH (sku:SKU {sku_id: $sku_id})
            MERGE (attr:Attr {attr_name: $attr_name, attr_value: $attr_value})
            MERGE (sku)-[:Have]->(attr)
        """, parameters_=attr)


if __name__ == '__main__':
    # 读取 MySQL 数据
    with pymysql.connect(**MYSQL_CONFIG) as connection:
        with connection.cursor(cursor=DictCursor) as cursor:
            sku_base_info = read_sku_base_info(cursor)
            sku_attr_info = read_sku_attr_info(cursor)

    print(f"读取到 {len(sku_base_info)} 条 SKU 基础信息")
    print(f"读取到 {len(sku_attr_info)} 条 SKU 属性信息")

    # 将数据写入 Neo4j
    with GraphDatabase.driver(
        uri=NEO4J_CONFIG["uri"],
        auth=(NEO4J_CONFIG["user"], NEO4J_CONFIG["password"])
    ) as driver:
        write_sku_base_info(driver, sku_base_info)
        write_sku_attr_info(driver, sku_attr_info)

    print("数据同步完成！")
