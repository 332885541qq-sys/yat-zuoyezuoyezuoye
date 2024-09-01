"""查看 MySQL 数据库概况"""
import pymysql

conn = pymysql.connect(host="localhost", port=3306, user="root", password="123456", database="mysql")
cursor = conn.cursor()

# MySQL 版本
cursor.execute("SELECT VERSION()")
print(f"MySQL 版本: {cursor.fetchone()[0]}")
print()

# 所有数据库
cursor.execute("SHOW DATABASES")
databases = [db[0] for db in cursor.fetchall() if db[0] not in ("information_schema", "performance_schema", "sys", "mysql")]
print(f"用户数据库: {databases}")
print()

# 查看每个用户数据库的表
for db in databases:
    cursor.execute(f"USE `{db}`")
    cursor.execute("SHOW TABLES")
    tables = [t[0] for t in cursor.fetchall()]
    print(f"数据库 [{db}] 的表 ({len(tables)} 个):")
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
        count = cursor.fetchone()[0]
        print(f"  {table}  ({count} 行)")
    print()

conn.close()
