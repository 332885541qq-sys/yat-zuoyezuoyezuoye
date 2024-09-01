import pymysql
from pymysql.cursors import DictCursor

from config import config


class MySQLRepository:
    def __init__(self):
        self.cursor = pymysql.connect(**config.MYSQL_CONFIG, autocommit=True).cursor(cursor=DictCursor)

    def get_std_name_by_synonym(self, entity_type, synonym):
        self.cursor.execute("""
            select
                std_name
            from entity_mapping
            where entity_type = %s
            and synonym = %s
            and is_reviewed = 1
        """, (entity_type, synonym))
        result = self.cursor.fetchone()
        if result:
            return result["std_name"]
        else:
            return None

    # ignore因为存在唯一性（unique_idx）约束，所以，有可能出现重复错误，ignore会忽略报错
    def add_synonym(self, entity_type, std_name, synonym, distance, is_reviewed):
        self.cursor.execute("""
            insert ignore into entity_mapping(entity_type, std_name, synonym, distance, is_reviewed)
            values (%s, %s, %s, %s, %s)
        """, (entity_type, std_name, synonym, distance, is_reviewed))

    def get_all_spus(self):
        self.cursor.execute("""
            select
                id spu_id,
                spu_name
            from spu_info
        """)
        result = self.cursor.fetchall()
        spu_names = [row['spu_name'] for row in result]
        spu_ids = [row['spu_id'] for row in result]
        return spu_names, spu_ids
