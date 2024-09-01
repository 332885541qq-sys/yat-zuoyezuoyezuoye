"""
MySQL -> Neo4j 数据同步测试脚本
使用 mock 数据验证同步逻辑，不依赖真实 MySQL 数据库
"""
import sys
import logging
from unittest.mock import MagicMock, patch

sys.path.insert(0, '.')

from src.datasync.mysql_data_sync import MySQLToNeo4jSync, MYSQL_CONFIG
from config.settings import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def test_sync_to_neo4j():
    """测试通用同步方法：mock MySQL 数据 -> 验证 Neo4j 写入"""

    # ==================== 1. 准备 mock 数据 ====================
    mock_persons = [
        {"name": "张艺谋", "birth": 1950},
        {"name": "李安", "birth": 1954},
        {"name": "陈凯歌", "birth": 1952},
    ]
    mock_movies = [
        {"title": "红高粱", "year": 1987, "director": "张艺谋"},
        {"title": "活着", "year": 1994, "director": "张艺谋"},
        {"title": "霸王别姬", "year": 1993, "director": "陈凯歌"},
        {"title": "卧虎藏龙", "year": 2000, "director": "李安"},
    ]

    # ==================== 2. 创建同步实例（mock 连接） ====================
    sync = MySQLToNeo4jSync(MYSQL_CONFIG, settings.NEO4J_URI, (settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD))

    # mock MySQL 连接和游标
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    sync._mysql_conn = mock_conn

    # mock Neo4j driver 和 session
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__.return_value = mock_session
    sync._neo4j_driver = mock_driver

    # ==================== 3. 测试人员同步 ====================
    print("=" * 60)
    print("测试 1: sync_persons（人员同步）")
    print("=" * 60)

    mock_cursor.fetchall.return_value = mock_persons
    count = sync.sync_persons(table_name="persons")

    assert count == 3, f"期望同步 3 条，实际 {count}"
    assert mock_session.run.call_count == 3, f"期望调用 session.run 3 次，实际 {mock_session.run.call_count} 次"

    # 验证第一次调用的 Cypher 和参数
    first_call = mock_session.run.call_args_list[0]
    assert "MERGE" in first_call.args[0], "Cypher 应包含 MERGE 语句"
    assert first_call.kwargs["name"] == "张艺谋"
    assert first_call.kwargs["birth"] == 1950

    print(f"  同步记录数: {count}")
    print(f"  session.run 调用次数: {mock_session.run.call_count}")
    print(f"  第一条参数: name={first_call.kwargs['name']}, birth={first_call.kwargs['birth']}")
    print("  [PASS] 人员同步测试通过\n")

    # 重置 mock
    mock_session.run.reset_mock()
    mock_cursor.fetchall.return_value = mock_movies

    # ==================== 4. 测试电影同步 ====================
    print("=" * 60)
    print("测试 2: sync_movies（电影同步）")
    print("=" * 60)

    count = sync.sync_movies(table_name="movies")

    assert count == 4, f"期望同步 4 条，实际 {count}"
    assert mock_session.run.call_count == 4, f"期望调用 session.run 4 次，实际 {mock_session.run.call_count} 次"

    # 验证最后一条电影数据
    last_call = mock_session.run.call_args_list[3]
    assert last_call.kwargs["title"] == "卧虎藏龙"
    assert last_call.kwargs["year"] == 2000
    assert last_call.kwargs["director"] == "李安"

    print(f"  同步记录数: {count}")
    print(f"  session.run 调用次数: {mock_session.run.call_count}")
    print(f"  最后一条参数: title={last_call.kwargs['title']}, year={last_call.kwargs['year']}, director={last_call.kwargs['director']}")
    print("  [PASS] 电影同步测试通过\n")

    # ==================== 5. 测试自定义字段映射 ====================
    print("=" * 60)
    print("测试 3: sync_to_neo4j（自定义字段映射）")
    print("=" * 60)

    mock_session.run.reset_mock()
    mock_cursor.fetchall.return_value = [
        {"person_name": "冯小刚", "born_year": 1958},
    ]

    create_cypher = "MERGE (p:Person {name: $name}) SET p.birth = $birth"
    params_mapping = {"person_name": "name", "born_year": "birth"}

    count = sync.sync_to_neo4j(
        query="SELECT person_name, born_year FROM directors",
        create_cypher=create_cypher,
        params_mapping=params_mapping,
    )

    assert count == 1
    call = mock_session.run.call_args_list[0]
    assert call.kwargs["name"] == "冯小刚"
    assert call.kwargs["birth"] == 1958

    print(f"  同步记录数: {count}")
    print(f"  映射后参数: name={call.kwargs['name']}, birth={call.kwargs['birth']}")
    print("  [PASS] 字段映射测试通过\n")

    # ==================== 6. 测试空数据 ====================
    print("=" * 60)
    print("测试 4: 空数据处理")
    print("=" * 60)

    mock_session.run.reset_mock()
    mock_cursor.fetchall.return_value = []

    count = sync.sync_to_neo4j(
        query="SELECT name FROM empty_table",
        create_cypher="MERGE (p:Person {name: $name})",
    )

    assert count == 0
    assert mock_session.run.call_count == 0

    print(f"  同步记录数: {count}")
    print(f"  session.run 调用次数: {mock_session.run.call_count}")
    print("  [PASS] 空数据处理测试通过\n")

    print("=" * 60)
    print("全部测试通过！")
    print("=" * 60)


if __name__ == "__main__":
    test_sync_to_neo4j()
