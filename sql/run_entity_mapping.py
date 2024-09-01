"""执行 entity_mapping 表创建脚本"""
import pymysql

# 连接 MySQL（不指定数据库，用于创建 mall 库）
conn = pymysql.connect(
    host="localhost",
    port=3306,
    user="root",
    password="123456",
    charset="utf8mb4",
)

with conn.cursor() as cursor:
    # 创建 mall 数据库（如果不存在）
    cursor.execute("CREATE DATABASE IF NOT EXISTS mall CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci")
    print("数据库 mall 已就绪")

conn.close()

# 连接到 mall 数据库执行建表 SQL
conn = pymysql.connect(
    host="localhost",
    port=3306,
    user="root",
    password="123456",
    database="mall",
    charset="utf8mb4",
)

sql = """
DROP TABLE IF EXISTS `entity_mapping`;
CREATE TABLE `entity_mapping`  (
  `id` int NOT NULL AUTO_INCREMENT COMMENT '主键',
  `entity_type` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '实体类型（spu_name,attr_name,attr_value）',
  `std_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '标准词',
  `synonym` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '同义词',
  `distance` double NULL DEFAULT NULL COMMENT '距离',
  `is_reviewed` int NULL DEFAULT NULL COMMENT '是否通过审核（1：审核通过，0：审核未通过）',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `unique_idx`(`std_name` ASC, `synonym` ASC) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;
"""

with conn.cursor() as cursor:
    # 分条执行（PyMySQL 不支持多语句用 execute 一次跑完带分号的情况）
    for stmt in sql.strip().split(";"):
        stmt = stmt.strip()
        if stmt:
            cursor.execute(stmt)
    conn.commit()
    print("表 entity_mapping 创建成功")

# 验证
with conn.cursor() as cursor:
    cursor.execute("SHOW TABLES")
    tables = cursor.fetchall()
    print(f"mall 数据库的表：{[t[0] for t in tables]}")

    cursor.execute("DESCRIBE entity_mapping")
    for row in cursor.fetchall():
        print(row)

conn.close()
