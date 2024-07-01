# 🚀 快速启动指南

## 第一步：确认 Ollama 已运行

```bash
# 查看已安装模型
ollama list

# 如未安装任何模型，先拉取一个（选一个即可）
ollama pull qwen3:0.6b    # 中文好，体积小（推荐先试这个）
ollma pull qwen2.5:7b   # 中文好，质量高
ollma pull llama3.1:8b  # 英文好
```

## 第二步：安装 Python 依赖

```bash
cd testcase_rag_system

# 推荐使用虚拟环境
python -m venv venv
# Windows:
venv\Scripts\activate.bat
# Mac/Linux:
source venv/bin/activate

# 安装依赖（首次约 3-5 分钟，需下载 PyTorch 等）
pip install -r requirements.txt
```

> ⚠️ `sentence-transformers` 首次运行会自动下载 `all-MiniLM-L6-v2` 模型（约 80MB）

## 第三步：启动服务

```bash
# 方式一：直接运行
python -m app.main

# 方式二：使用 uvicorn（支持热重载）
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

看到以下输出说明启动成功：
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

## 第四步：访问系统

| 地址 | 说明 |
|------|------|
| http://localhost:8000/ui/ | Web 界面 |
| http://localhost:8000/docs | Swagger API 文档 |
| http://localhost:8000/api/v1/health | 健康检查 |

## 第五步：导入示例数据（可选）

将 `data/samples/sample_testcases.json` 通过 Web 界面的「数据管理」标签页上传，
系统会自动将其向量化并存入 Chroma 向量库，供 RAG 检索使用。

## 常见问题

### Ollama 连接失败
```bash
# 确认 Ollama 服务运行
curl http://localhost:11434/api/tags

# 如未运行，手动启动
ollma serve
```

### `qwen3:0.6b` 生成结果不稳定
`qwen3:0.6b` 是 6B 小模型，JSON 输出可能不稳定。
建议 pull 更大的模型：`ollma pull qwen2.5:7b`（需要约 5GB 磁盘）

### `sentence-transformers` 下载慢
```bash
# 使用国内镜像
set HF_ENDPOINT=https://hf-mirror.com
pip install -r requirements.txt
```

### 端口 8000 被占用
修改 `config/settings.py` 中的 `PORT` 或创建 `.env` 文件：
```
PORT=8001
```
