# RAGFlow v0.22.1 一键部署脚本（Windows 11 + Docker Desktop + WSL2）
# 用法：powershell -ExecutionPolicy Bypass -File D:\AI_knowledge_base\deploy\ragflow\deploy_ragflow.ps1
# 可选参数：-RepoDir "D:\其他路径\ragflow"（仓库顶层目录，内含 docker\docker-compose.yml）
#           -Distro "Ubuntu"（WSL 发行版名，以 wsl -l -v 的 NAME 列为准）
# 前置：Docker Desktop 已安装并运行、WSL2 可用、.wslconfig 已复制到用户目录
# 配套教程：D:\AI_knowledge_base\RAG知识库手动部署教程.md
param(
    [string]$RepoDir = '',
    [string]$Distro = 'Ubuntu'
)
$ErrorActionPreference = 'Stop'
$Root = 'D:\AI_knowledge_base\deploy\ragflow'

function Step($msg) { Write-Host "`n=== $msg ===" -ForegroundColor Cyan }

Step '1/6 检查 Docker 与 Compose 版本'
$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) { throw 'docker 未找到。请先安装并启动 Docker Desktop（需要管理员权限）。' }
& docker version
if ($LASTEXITCODE -ne 0) { throw 'Docker 引擎未运行，请先启动 Docker Desktop。' }
& docker compose version
if ($LASTEXITCODE -ne 0) { throw 'docker compose 不可用，要求 >= v2.26.1。' }
Write-Host 'Docker 检查通过'

Step '2/6 准备 RAGFlow 仓库'
$zip = Join-Path $Root 'ragflow-v0.22.1.zip'
$top = $null
if ($RepoDir -and (Test-Path (Join-Path $RepoDir 'docker\docker-compose.yml'))) {
    $top = Get-Item $RepoDir
} else {
    $top = Get-ChildItem -Path $Root -Directory -ErrorAction SilentlyContinue |
           Where-Object { Test-Path (Join-Path $_.FullName 'docker\docker-compose.yml') } |
           Select-Object -First 1
}
if (-not $top) {
    if (-not (Test-Path $zip)) {
        Write-Host '未找到 RAGFlow 仓库，请任选一种方式准备后重跑本脚本：' -ForegroundColor Yellow
        Write-Host '  A) git clone https://github.com/infiniflow/ragflow.git 然后 git checkout -f v0.22.1'
        Write-Host '  B) 浏览器下载 https://github.com/infiniflow/ragflow/archive/refs/tags/v0.22.1.zip'
        Write-Host "     放到 $Root 后重跑（脚本会自动解压）"
        Write-Host '  C) 用 -RepoDir 参数指定已解压的仓库顶层目录'
        throw "仓库未就绪：$zip"
    }
    Write-Host '正在解压官方仓库...'
    Expand-Archive -Path $zip -DestinationPath $Root -Force
    $top = Get-ChildItem -Path $Root -Directory |
           Where-Object { Test-Path (Join-Path $_.FullName 'docker\docker-compose.yml') } |
           Select-Object -First 1
}
if (-not $top) { throw '解压后未找到 docker\docker-compose.yml' }
$dockerDir = Join-Path $top.FullName 'docker'
Write-Host "仓库目录: $dockerDir"

Step '3/6 写入本机调优 .env'
Copy-Item (Join-Path $Root '.env') (Join-Path $dockerDir '.env') -Force
Write-Host '.env 已写入（华为云镜像 / 12GiB 容器内存上限 / HF 国内镜像 / 不启用内置 TEI）'

Step '4/6 校验 vm.max_map_count（Elasticsearch 硬要求 262144）'
Write-Host "WSL 发行版: $Distro（以 wsl -l -v 的 NAME 列为准，可用 -Distro 覆盖）"
try {
    $val = & wsl -d $Distro sysctl -n vm.max_map_count 2>&1 | Out-String
    Write-Host "当前值: $($val.Trim())"
    if ([int]$val.Trim() -lt 262144) {
        Write-Warning '低于 262144。永久方案是 .wslconfig 的 kernelCommandLine，执行 wsl --shutdown 后重跑本步；'
        Write-Warning 'WSL 内 sysctl -w 需 root 且重启即失效，不作为修复手段。'
    }
} catch {
    Write-Warning "wsl 调用失败（发行版名可能不是 '$Distro'，用 wsl -l -v 查实际 NAME）。"
    Write-Warning '  永久方案：复制 wslconfig 到 C:\Users\admin\.wslconfig 并执行 wsl --shutdown'
}

Step '5/6 启动容器栈（首次会拉取数 GB 镜像，请耐心等待）'
Push-Location $dockerDir
try {
    & docker compose -f docker-compose.yml pull
    & docker compose -f docker-compose.yml up -d
} finally {
    Pop-Location
}
if ($LASTEXITCODE -ne 0) { throw 'docker compose up 失败，请检查镜像拉取日志。' }

Step '6/6 等待服务就绪'
$ok = $false
for ($i = 1; $i -le 60; $i++) {
    Start-Sleep -Seconds 5
    try {
        $r = Invoke-WebRequest -Uri 'http://localhost:80' -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
        if ($r.StatusCode -lt 500) { $ok = $true; break }
    } catch { }
    Write-Host "  等待中 ... $i/60"
}
if ($ok) {
    Write-Host "`nRAGFlow 已就绪：" -ForegroundColor Green
    Write-Host '  Web UI  : http://localhost'
    Write-Host '  API     : http://localhost:9380'
    Write-Host '  首次使用需在 Web UI 注册账号并登录。'
} else {
    Write-Warning 'Web 未在 5 分钟内就绪，请检查日志：'
    Write-Host "  cd `"$dockerDir`"; docker compose logs -f ragflow"
}
Write-Host "`n下一步（详见教程第 5 步）："
Write-Host '  1) 模型供应商添加 Ollama，类型 embedding，模型 bge-m3，'
Write-Host '     地址 http://host.docker.internal:11434（Ollama 需设 OLLAMA_HOST=0.0.0.0:11434）'
Write-Host '  2) 添加外部 AI API 作为 chat 模型，系统模型设置里选好两者'
Write-Host '  3) 上传 D:\RAG\corpus 文件，注入 manifest.jsonl 的 meta_fields'
