"""创建测试图片 chinese_tra.jpg（含繁体中文文本）"""
from PIL import Image, ImageDraw, ImageFont
import os

img = Image.new("RGB", (600, 300), "white")
draw = ImageDraw.Draw(img)

font = None
for fp in ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/simsun.ttc"]:
    if os.path.exists(fp):
        font = ImageFont.truetype(fp, 36)
        break
if font is None:
    font = ImageFont.load_default()

text_lines = ["繁體中文測試", "這是一個OCR識別測試", "EasyOCR with Traditional Chinese", "Hello World 2024"]
y = 30
for line in text_lines:
    draw.text((50, y), line, fill="black", font=font)
    y += 60

img.save("chinese_tra.jpg", "JPEG")
print("测试图片已创建: chinese_tra.jpg")
