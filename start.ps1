# 激活虚拟环境
if (Test-Path ".venv/Scripts/Activate.ps1") {
    & ".venv/Scripts/Activate.ps1"
} else {
    Write-Host "创建虚拟环境..."
    python -m venv .venv
    & ".venv/Scripts/Activate.ps1"
    
    Write-Host "安装后端依赖..."
    pip install -r backend/requirements.txt
}

# 安装前端依赖
if (-not (Test-Path "frontend/node_modules")) {
    Write-Host "安装前端依赖..."
    Set-Location frontend
    npm install
    Set-Location ..
}

# 启动后端服务器
$backendJob = Start-Job -ScriptBlock {
    Set-Location $using:PWD
    python backend/src/server.py
}

# 启动前端开发服务器
$frontendJob = Start-Job -ScriptBlock {
    Set-Location $using:PWD/frontend
    npm start
}

Write-Host "正在启动服务..."
Write-Host "后端服务器 Job ID: $($backendJob.Id)"
Write-Host "前端服务器 Job ID: $($frontendJob.Id)"

# 等待服务启动
Start-Sleep -Seconds 5

# 检查服务状态
$backendState = Receive-Job $backendJob
$frontendState = Receive-Job $frontendJob

Write-Host "`n后端服务器输出:"
Write-Host $backendState
Write-Host "`n前端服务器输出:"
Write-Host $frontendState

Write-Host "`n服务已启动!"
Write-Host "- 前端: http://localhost:3000"
Write-Host "- 后端: http://localhost:5000"
Write-Host "`n按 Ctrl+C 停止所有服务"

try {
    # 保持脚本运行
    while ($true) {
        Start-Sleep -Seconds 1
        
        # 检查服务是否还在运行
        if ($backendJob.State -ne "Running") {
            Write-Host "后端服务已停止!"
            break
        }
        if ($frontendJob.State -ne "Running") {
            Write-Host "前端服务已停止!"
            break
        }
    }
}
finally {
    # 清理
    Stop-Job $backendJob
    Stop-Job $frontendJob
    Remove-Job $backendJob
    Remove-Job $frontendJob
}