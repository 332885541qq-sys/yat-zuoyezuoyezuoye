@echo off
echo ===================================================
echo   智能测试用例系统 - 安装脚本
echo   LangChain + MCP + RAG + Ollama
echo ===================================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.10+
    pause
    exit /b 1
)

echo [1/4] 创建虚拟环境...
python -m venv venv
call venv\Scripts\activate.bat

echo.
echo [2/4] 升级 pip...
python -m pip install --upgrade pip

echo.
echo [3/4] 安装 Python 依赖（可能需要几分钟）...
pip install -r requirements.txt

echo.
echo [4/4] 安装完成！
echo.
echo ========== 下一步 ==========
echo 1. 确保 Ollama 已安装并运行
echo    ＞ 下载：https://ollama.com/download
echo    ＞ 拉取模型：ollama pull qwen2.5:7b
echo.
echo 2. 启动系统：
echo    ＞ 方式一：双击 run.bat
echo    ＞ 方式二：python -m app.main
echo.
echo 3. 访问 Web 界面：
echo    ＞ http://localhost:8000/ui/
echo.
pause
