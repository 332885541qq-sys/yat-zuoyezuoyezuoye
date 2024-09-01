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


def get_person_info_by_name(name):
    """根据姓名查询 Person 节点信息"""

    # execute_query() 方法签名：
    #   execute_query(
    #       query: str,            # 要执行的 Cypher 查询语句
    #       parameters_: dict = None,  # 查询参数（可选）
    #       database_: str = None,     # 目标数据库（可选，默认为配置的默认数据库）
    #       **kwargs               # 其他配置选项
    #   ) -> EagerResult
    #
    # 返回值 EagerResult 包含：
    #   records - 查询结果记录列表
    #   summary - 执行摘要（命中数、耗时等）
    #   keys    - 返回结果的字段名列表

    with GraphDatabase.driver(URI, auth=AUTH) as driver:
        result, summary, keys = driver.execute_query(
            """
            MATCH (n:Person {name: $name}) RETURN n
            """,
            database_="neo4j",
            parameters_={"name": name},
        )
        person_info = []
        for record in result:
            person_node = record["n"]
            person_info.append({
                "name": person_node.get("name"),
                "birth": person_node.get("birth"),
            })
        return person_info


if __name__ == "__main__":
    print(f"URI: {URI}")
    print(f"User: {AUTH[0]}")
    print()

    # ==================== 1. 创建 Driver 并验证连接 ====================
    with GraphDatabase.driver(URI, auth=AUTH) as driver:
        driver.verify_connectivity()
        print("Connection established.")
        print()

        # ==================== 2. 创建测试数据（含 birth 属性） ====================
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
        print(f"电影数据已创建：{len(movies)} 条")

        # 给张艺谋添加 birth 属性
        driver.execute_query(
            """
            MATCH (p:Person {name: $name})
            SET p.birth = $birth
            """,
            parameters_={"name": "张艺谋", "birth": 1950},
            database_="neo4j",
        )
        print("已为张艺谋添加 birth 属性: 1950")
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

        print(f"查询返回了 {len(records)} 条记录")
        print(f"字段名: {keys}")
        print()
        for record in records:
            print(f"{record['director']}在{record['year']}年拍摄了《{record['movie']}》")

    # ==================== 4. 使用 get_person_info_by_name 查询 ====================
    print()
    name_to_query = "张艺谋"
    info = get_person_info_by_name(name_to_query)
    print(f"Information for {name_to_query}: {info}")
