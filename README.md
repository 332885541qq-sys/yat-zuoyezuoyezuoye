# 智能测试用例系统

基于 **LangChain + MCP + RAG + Ollama** 的本地化智能测试用例生成与管理系统。

## 功能特性

| 功能 | 说明 |
|------|------|
| 智能生成 | 根据需求描述，AI 自动生成结构化测试用例 |
| RAG 检索 | 从向量库检索历史用例，复用已有测试经验 |
| 质量评审 | AI 自动评审用例覆盖率、清晰度、可验证性 |
| 自优化 | 生成评审优化自动循环，提升用例质量 |
| 智能问答 | 基于 RAG 知识库回答测试相关问题 |
| MCP 协议 | 标准 MCP 接口，支持 Claude/Cursor 等 AI 工具调用 |

## 技术架构

```
前端 Web UI (HTML/JS + FastAPI)
        |
   FastAPI 后端 (/api/v1/...)
        |
LangChain Agent / RAG Vector DB / MCP Server
        |
   Ollama 本地模型 (qwen3/deepseek-coder)
```

## 快速开始

### 1. 安装 Ollama

```bash
# Windows: 访问 https://ollama.com/download 下载安装
# Mac/Linux:
curl -fsSL https://ollama.com/install.sh | sh
```

### 2. 确认模型

```bash
ollma list
# 如果已有 qwen3:0.6b 或 deepseek-coder:1.3b 可直接使用
# 否则拉取一个模型（任选一）：
ollma pull qwen3:0.6b     # 中文好，体积小（推荐）
ollma pull qwen2.5:7b    # 中文好，质量高（需要 5GB）
ollma pull llama3.1:8b   # 英文好
```

### 3. 安装依赖

```bash
cd testcase_rag_system
pip install -r requirements.txt
```

> `sentence-transformers` 首次运行会自动下载 `all-MiniLM-L6-v2`（约 80MB）

### 4. 启动服务

```bash
python -m app.main
# 或
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 5. 访问系统

- **Web 界面**：http://localhost:8000/ui/
- **API 文档**：http://localhost:8000/docs
- **健康检查**：http://localhost:8000/api/v1/health

## 使用指南

### 生成测试用例
1. 进入「生成用例」标签页
2. 输入需求描述，例如：`用户登录功能：支持手机号+验证码，验证码5分钟内有效，连续输错3次锁定10分钟`
3. 设置生成数量和模块名称
4. 点击「生成测试用例」

### 检索历史用例
进入「检索用例」标签页，输入关键词检索向量库中的历史用例。

### 评审用例
进入「用例评审」标签页，粘贴测试用例 JSON，获取 AI 优化建议。

### 导入数据
将已有测试用例 JSON 文件通过「数据管理」标签页上传，系统自动向量化存入 Chroma。

## MCP 协议集成

本系统实现了 MCP（Model Context Protocol）标准接口，可被 Claude Desktop、Cursor 等调用。

编辑 Claude Desktop 配置文件（`%APPDATA%\Claude\claude_desktop_config.json`）：

```json
{
  "mcpServers": {
    "testcase-generator": {
      "command": "python",
      "args": ["-m", "app.mcp_server.mcp_server"],
      "cwd": "c:/Users/v_yatnyang/CodeBuddy/20260611092719/testcase_rag_system"
    }
  }
}
```

重启 Claude Desktop 后，可直接对话调用：
> "帮我为「用户注册功能」生成10个测试用例"

## 项目结构

```
testcase_rag_system/
 app/
   main.py               # FastAPI 主入口
   api/routes.py         # RESTful API 路由
   models/ollama_manager.py  # Ollama 模型封装
   services/rag_service.py    # RAG 向量库服务
   services/testcase_generator.py # 测试用例生成核心
   tools/testcase_tools.py      # LangChain Tool 定义
   mcp_server/mcp_server.py    # MCP 协议服务
 config/settings.py       # 配置
 data/samples/            # 示例测试用例
 frontend/templates/      # Web UI
 requirements.txt
 README.md
 QUICKSTART.md
```

## 配置说明

编辑 `config/settings.py` 或创建 `.env` 文件：

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_LLM_MODEL=qwen3:0.6b
DEBUG=true
PORT=8000
TOP_K_RETRIEVAL=5
```

## 常见问题

**Q: Ollama 连接失败**
A: 确认 Ollama 已启动，访问 http://localhost:11434 验证，或运行 `ollma serve` 启动服务。

**Q: 生成的用例格式不正确**
A: 不同模型 JSON 输出稳定性不同，建议优先使用 `qwen2.5:7b` 或 `qwen3:0.6b`。

**Q: sentence-transformers 下载慢**
A: 配置国内镜像 `set HF_ENDPOINT=https://hf-mirror.com` 后重新安装。

## 许可证

MIT License
