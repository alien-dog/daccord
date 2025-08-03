#!/bin/bash

# 检查是否存在虚拟环境
if [ ! -d ".venv" ]; then
    echo "创建虚拟环境..."
    python -m venv .venv
fi

# 激活虚拟环境
source .venv/bin/activate

# 安装后端依赖
if [ ! -f ".venv/installed" ]; then
    echo "安装后端依赖..."
    pip install -r backend/requirements.txt
    touch .venv/installed
fi

# 安装前端依赖
if [ ! -d "frontend/node_modules" ]; then
    echo "安装前端依赖..."
    (cd frontend && npm install)
fi

# 启动后端服务器
echo "启动后端服务器..."
python backend/src/server.py &
BACKEND_PID=$!

# 启动前端开发服务器
echo "启动前端服务器..."
(cd frontend && npm start) &
FRONTEND_PID=$!

echo "服务已启动!"
echo "- 前端: http://localhost:3000"
echo "- 后端: http://localhost:5000"
echo "按 Ctrl+C 停止所有服务"

# 等待任意子进程结束
wait -n

# 清理
kill $BACKEND_PID 2>/dev/null
kill $FRONTEND_PID 2>/dev/null

echo "服务已停止"