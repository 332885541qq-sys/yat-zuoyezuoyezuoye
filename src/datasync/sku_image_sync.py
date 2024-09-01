import sys
from pathlib import Path
import easyocr
import pymysql
from neo4j import GraphDatabase
from pymysql .cursors import DictCursor

# 将项目根目录加入sys .path
PROJECT_ROOT = Path ( file  ).resolve ().parent .parent .parent
 if str(PROJECT_ROOT) not in sys .path :
     sys .path .insert(0 , str(PROJECT_ROOT))
     sys .path .insert(0 , str(PROJECT_ROOT / "src "))
     sys .path .insert(0 , str(PROJECT_ROOT / "external_lib "/"uie_pytorch "))

 from configs import config
 from uie_predictor import UIEPredictor
 from agent import spell_check_agent

 #[{'sku_id ': 36 , 'img_url ': '/data/images/36/1 .jpg '},
 # {'sku_id ': 36 , 'img_url ': '/data/images/36/2 .jpg '},。。。]
 def get_sku_image_url ():
     with pymysql .connect(**config .MYSQL_CONFIG) as connection :
         with connection .cursor (cursor=DictCursor) as cursor :
             cursor .execute("""
                 select
                    sku_id ,
                    img_url
                from sku_image
                where img_url like '/data%'
            """)
            return cursor .fetchall()

#{'sku_id ': [36 , 39 , 40 ,   ], 'image_text ': ['购买客户尊享会员服务免心,用的更加安心!正联官方正品全国联保',  ]}
def get_sku_image_text(sku_image_url):
    sku_image_text = {'sku_id ': [], 'image_text ': []}
    reader = easyocr .Reader (['ch_sim ', 'en '])
    for item in sku_image_url :
        # {'sku_id ': 36 , 'img_url ': '/data/images/36/1 .jpg '}
        url = config .ROOT_DIR / item ['img_url '][1 :]
        result = reader .readtext(str(url), detail=0)
        image_text = "".join(result)

        sku_image_text ['sku_id '].append (item ['sku_id '])
        sku_image_text ['image_text '].append (image_text)
    return sku_image_text

def check_sku_image_text(sku_image_text):
    agent = spell_check_agent .SpellCheckAgent(
        model="gpt-4o ",          # 可替换为"claude-3-5-sonnet " 等
        temperature=0 .2 ,         # 低温度提高确定性
        use_tools=True ,          # 启用词典查询等工具
    )

    for i , text in enumerate(sku_image_text ['image_text ']):
        #print(f"\n【案例{i }】")
        print(f"原文: {text}")

        result = agent .correct(text)
        sku_image_text ['image_text '][i] = result .corrected_text
        print(f"纠正后: {result .corrected_text}")
    return sku_image_text

def get_sku_desc ():
    sku_desc = {'sku_id ': [], 'sku_desc ': []}
    with pymysql .connect(**config .MYSQL_CONFIG) as connection :
        with connection .cursor (cursor=DictCursor) as cursor :
            cursor .execute("""
                select
                    id sku_id ,
                    sku_desc
                from sku_info
            """)
            result = cursor .fetchall()
    for item in result :
        sku_desc ['sku_id '].append (item ['sku_id '])
        sku_desc ['sku_desc '].append (item ['sku_desc '])
    return sku_desc


def get_sku_entity(sku_text , schema):
    sku_entity = []
    sku_ids = sku_text ['sku_id ']
    ie = UIEPredictor(model='uie-base ', task_path=config .CHECKPOINT_DIR /'uie/model_best ', schema=schema)
    result = ie(sku_text ['sku_text '])
    for index , item in enumerate(result):
      # {'商品': [{'end ': 11 ,
           #            'probability ': np .float32(0 .9996733),
           #            'start ': 0 ,
           #            'text ': '小米12S Ultra '}],
       #  '颜色': [{'end ': 63 ,
       #            'probability ': np .float32(0 .999913),
       #            'start ': 60 ,
       #            'text ': '冷杉绿'}
       for key , value in item .items():
           sku_id = sku_ids [index]
           attr_name = key
           attr_value = value [0]['text ']
           sku_entity.append ({
                'sku_id ': sku_id ,
                 'attr_name ': attr_name ,
                 'attr_value ': attr_value
            })
    return sku_entity

def write_sku_entity(sku_entity):
    with GraphDatabase .driver(uri=config .NEO4J_CONFIG ["uri"],
                              auth=(config .NEO4J_CONFIG ["user "], config .NEO4J_CONFIG ["password "])) as driver :
        for entity in sku_entity :
            # {'sku_id ': 1 , 'attr_name ': '颜色', 'attr_value ': '绿色'}
            driver .execute_query("""
                MATCH (sku :SKU {sku_id :$sku_id})
                OPTIONAL MATCH (sku)-[:Have]->(attr_exist:Attr{attr_name:$attr_name})
                WITH sku ,attr_exist
                WHERE attr_exist is null
                MERGE (attr :Attr {attr_name:$attr_name , attr_value:$attr_value})
                MERGE (sku)-[:Have]->(attr)
        """, parameters_=entity)

if __name__ == '__main__':
# 1 .获取商品的image_url
sku_image_url = get_sku_image_url ()
#print("sku_image_url :", sku_image_url)
# 2 .识别商品图片中的文字
sku_image_text = get_sku_image_text(sku_image_url)
#print("sku_image_text :", sku_image_text)
# 3 .对识别结果进行纠错
checked_sku_image_text = check_sku_image_text(sku_image_text)
#print("checked_sku_image_text :", checked_sku_image_text)

# 4 .获取sku_info中的商品描述
sku_desc = get_sku_desc ()
#print("sku_desc :", sku_desc)

# 5 .合并商品描述和图片中的文本
sku_text = {
      'sku_id ': sku_desc ['sku_id '] + checked_sku_image_text ['sku_id '],
      'sku_text ': sku_desc ['sku_desc '] + checked_sku_image_text ['image_text ']
}
#print("合并后：", sku_text)

# 6 .对（图片中的文本+商品描述）进行实体抽取
schema = [
    "尺码",
    "观看距离",
    "分辨率",
    "屏幕尺寸",
    "电视类型",
    "版本",
    "颜色",
    "机身内存",
    "运行内存",
    "处理器或内存",
    "内存",
    "硬盘",
    "显卡",
    "处理器",
    "类别",
    "分类",
    "是否有机",
    "粮食调味",
    "面部护肤",
    "香水彩妆",
    "功效",
    "香调",
    "电池容量",
    "摄像头像素",
    "散热方式",
    "解锁方式",
]
sku_entity = get_sku_entity(sku_text , schema)
#print(sku_entity)

# 7 .将结果写入图数据库
write_sku_entity(sku_entity)
