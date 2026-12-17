@echo off
REM ============================================================
REM  RAG 知识库服务一键启动脚本
REM  顺序：Ollama -> Docker Desktop -> 等待就绪 -> 拉起 RAGFlow 容器栈
REM  用法：双击运行，或放进启动文件夹实现开机自启
REM ============================================================

echo [1/4] 检查 Ollama...
curl -s -m 3 http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo      Ollama 未运行，正在启动...
    start "" "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"
    REM 等待 Ollama 就绪（最多 30 秒）
    for /l %%i in (1,1,10) do (
        timeout /t 3 /nobreak >nul
        curl -s -m 3 http://localhost:11434/api/tags >nul 2>&1
        if not errorlevel 1 goto ollama_ok
    )
    echo      [警告] Ollama 30 秒内未就绪，请稍后手动确认
) else (
    echo      Ollama 已在运行
)
:ollama_ok

echo [2/4] 检查 Docker Desktop...
docker version >nul 2>&1
if errorlevel 1 (
    echo      Docker 未运行，正在启动...
    REM 按本机实测路径启动（用户级安装）；其他机器可对照修改
    set "DD_EXE=%LOCALAPPDATA%\Programs\DockerDesktop\frontend\Docker Desktop.exe"
    if not exist "%DD_EXE%" set "DD_EXE=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
    if not exist "%DD_EXE%" (
        echo      [错误] 找不到 Docker Desktop.exe，请手动启动后重跑本脚本
        pause
        exit /b 1
    )
    start "" "%DD_EXE%"
    echo      等待 Docker 就绪（最多 120 秒）...
    for /l %%i in (1,1,40) do (
        timeout /t 3 /nobreak >nul
        docker version >nul 2>&1
        if not errorlevel 1 goto docker_ok
    )
    echo      [错误] Docker 120 秒内未就绪，请手动打开 Docker Desktop 后重跑本脚本
    pause
    exit /b 1
) else (
    echo      Docker 已在运行
)
:docker_ok

echo [3/4] 拉起 RAGFlow 容器栈...
REM 自动定位：%~dp0 = 本脚本所在目录（即克隆本仓库的根目录），无需手改路径
cd /d "%~dp0ragflow-0.22.1\docker" || (
    echo      [错误] 找不到 ragflow-0.22.1\docker 目录。
    echo      请确认已把 ragflow-v0.22.1.zip 放到本脚本同目录并解压（见手册步骤 3 / 0.5）。
    pause
    exit /b 1
)
docker compose start

echo [4/4] 容器状态（ES 初始化需 2-5 分钟，Web 可能短暂 502）：
docker compose ps

echo.
echo ============================================================
echo  完成！浏览器打开 http://localhost 验证。
echo  若 502 请等 2-5 分钟（Elasticsearch 初始化）后刷新。
echo ============================================================
pause