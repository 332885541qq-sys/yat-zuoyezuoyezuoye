"""
EasyOCR 繁体中文 + 英文识别
使用 CPU 模式，避免 GPU 内存不足
"""
import easyocr

reader = easyocr.Reader(['ch_tra', 'en'], gpu=False)
result = reader.readtext('chinese_tra.jpg', detail=0)  # detail=0 只显示文本内容
print(result)
