#!/usr/bin/env python3
"""
安装辅助脚本 - 适用于 Mac/Linux 用户
用法：python install.py
"""

import os
import sys
import subprocess
import platform

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def run(cmd: list, cwd: str = None, check: bool = True):
    print(f"\n>>> {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd or BASE_DIR, check=check)
    return result


def main():
    print("=" * 50)
    print("  智能测试用例系统 - 安装脚本")
    print("  LangChain + MCP + RAG + Ollama")
    print("=" * 50)

    # 1. 检查 Python 版本
    py_version = sys.version_info
    if py_version < (3, 10):
        print(f"[错误] Python 版本过低：{py_version.major}.{py_version.minor}，需要 3.10+")
        sys.exit(1)
    print(f"[✓] Python {py_version.major}.{py_version.minor}")

    # 2. 创建虚拟环境
    venv_dir = os.path.join(BASE_DIR, "venv")
    if not os.path.exists(venv_dir):
        print("\n[1/4] 创建虚拟环境...")
        run([sys.executable, "-m", "venv", "venv"])
    else:
        print("\n[1/4] 虚拟环境已存在，跳过")

    # 3. 确定 activate 路径
    if platform.system() == "Windows":
        pip_exe = os.path.join(venv_dir, "Scripts", "pip.exe")
        python_exe = os.path.join(venv_dir, "Scripts", "python.exe")
    else:
        pip_exe = os.path.join(venv_dir, "bin", "pip")
        python_exe = os.path.join(venv_dir, "bin", "python")

    # 4. 安装依赖
    print("\n[2/4] 升级 pip...")
    run([pip_exe, "install", "--upgrade", "pip"])

    print("\n[3/4] 安装 Python 依赖（可能需要几分钟）...")
    run([pip_exe, "install", "-r", os.path.join(BASE_DIR, "requirements.txt")])

    # 5. 提示 Ollama
    print("\n[4/4] 安装完成！")
    print("\n" + "=" * 50)
    print("  下一步：")
    print("  1. 安装并启动 Ollama：https://ollama.com/download")
    print("  2. 拉取模型：ollama pull qwen2.5:7b")
    print("  3. 启动系统：python -m app.main")
    print("  4. 访问：http://localhost:8000/ui/")
    print("=" * 50)

    if platform.system() == "Windows":
        input("\n按回车键退出...")


if __name__ == "__main__":
    main()
