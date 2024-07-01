@echo off
echo 启动智能测试用例系统...
echo.

REM 激活虚拟环境
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
)

REM 检查 Ollama 是否运行
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo [警告] 未检测到 Ollama 服务，请先启动 Ollama
    echo         下载：https://ollama.com/download
    echo.
    pause
)

REM 启动 FastAPI 服务
echo 启动 Web 服务，访问：http://localhost:8000/ui/
echo 停止服务请按 Ctrl+C
echo.
python -m app.main
pause
