# 部署后自检脚本：检查容器、端口、embedding 服务
$ErrorActionPreference = 'Continue'
Write-Host '=== 容器状态 ===' -ForegroundColor Cyan
& docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

Write-Host "`n=== 端口探测 ===" -ForegroundColor Cyan
foreach ($p in @(80, 9380, 11434, 1200, 9001)) {
    $r = Test-NetConnection -ComputerName 127.0.0.1 -Port $p -InformationLevel Quiet -WarningAction SilentlyContinue
    "{0,-6} {1}" -f $p, $(if ($r) { 'LISTENING' } else { '-' })
}

Write-Host "`n=== Ollama embedding ===" -ForegroundColor Cyan
try {
    $body = @{ model = 'bge-m3'; input = @('测试文本') } | ConvertTo-Json
    $r = Invoke-RestMethod -Uri 'http://localhost:11434/api/embed' -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 30
    "OK | 向量维度 {0}" -f $r.embeddings[0].Count
} catch {
    'Ollama 未就绪或模型未拉取，请运行: ollama pull bge-m3'
}

Write-Host "`n=== RAGFlow Web ===" -ForegroundColor Cyan
try {
    $r = Invoke-WebRequest -Uri 'http://localhost' -UseBasicParsing -TimeoutSec 10
    "HTTP {0}" -f $r.StatusCode
} catch { 'Web 未就绪，查看: docker compose logs -f ragflow' }
