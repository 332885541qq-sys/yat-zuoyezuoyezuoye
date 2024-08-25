"""
Neo4j 连接与查询测试
按照文档示例：验证连接 -> 创建测试数据 -> 执行查询
"""
import sys
sys.path.insert(0, '.')

from neo4j import GraphDatabase
from config.settings import settings

URI = settings.NEO4J_URI
AUTH = (settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD)

print(f"URI: {URI}")
print(f"User: {AUTH[0]}")
print()

# ==================== 1. 创建 Driver 并验证连接 ====================
with GraphDatabase.driver(URI, auth=AUTH) as driver:
    driver.verify_connectivity()
    print("Connection established.")
    print()

    # ==================== 2. 创建测试数据 ====================
    # 清除旧数据（避免重复）
    driver.execute_query("MATCH (n) DETACH DELETE n", database_="neo4j")

    movies = [
        ("张艺谋", "红高粱", 1987),
        ("张艺谋", "活着", 1994),
        ("张艺谋", "英雄", 2002),
    ]
    for name, title, year in movies:
        driver.execute_query(
            """
            CREATE (p:Person {name: $name})-[:DIRECTED]->(m:Movie {title: $title, year: $year})
            """,
            parameters_={"name": name, "title": title, "year": year},
            database_="neo4j",
        )
    print(f"测试数据已创建：{len(movies)} 条")
    print()

    # ==================== 3. 执行查询（文档示例） ====================
    records, summary, keys = driver.execute_query(
        """
        MATCH (p:Person {name: $name})-[r:DIRECTED]->(m:Movie)
        WHERE m.year > $year
        RETURN p.name AS director, m.year AS year, m.title AS movie
        """,
        parameters_={"name": "张艺谋", "year": 1990},
        database_="neo4j",
    )

    # 处理结果
    print(f"查询返回了 {len(records)} 条记录")
    print(f"字段名: {keys}")
    print()
    for record in records:
        print(f"{record['director']}在{record['year']}年拍摄了《{record['movie']}》")
