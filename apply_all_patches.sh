#!/bin/bash
# =============================================================================
# RAGFlow v0.22.1 一键补丁脚本
# 用途：重建容器后恢复所有必要补丁（幂等，已打的补丁会跳过）
# 用法：bash apply_all_patches.sh
#
# 补丁清单：
#   P1  document_app.py     附件上传 request.file → request.files（Quart bug）
#   P2a mind_map_extractor  import truncate
#   P2b mind_map_extractor  __call__ 单段超长截断
#   P2c mind_map_extractor  _list_to_kv unhashable 容错
#   P2d mind_map_extractor  _process_document 超时保护 + 超限减半重试
#   P3  embedding_model.py  OllamaEmbed.encode 按 token 截断（bge-m3 超限关键修复）
#   P4  MySQL tenant_llm    qwen4-35b-a3b max_tokens 8192 → 128000
#   P5  .env                RAGFLOW_SECRET_KEY 固定化
#   ... P6~P18 见下方 PATCHES 清单 ...
#   P19 dialog_service.py   检索query企业资质扩展（投标问题同时搜到证照/财务/业绩/人员/信用）
#   P19b dialog_service.py  修复P19合并丢失doc_id（decorate_answer KeyError）
# =============================================================================

set -uo pipefail

# ---------- 配置 ----------
# Docker 可执行文件：优先用环境变量 DOCKER_BIN，其次用 PATH 里的 docker，最后回退常见安装路径
if [ -n "${DOCKER_BIN:-}" ]; then
    DOCKER="$DOCKER_BIN"
elif command -v docker >/dev/null 2>&1; then
    DOCKER="docker"
else
    DOCKER="/c/Program Files/Docker/Docker/resources/bin/docker.exe"
fi
RAGFLOW_CONTAINER="docker-ragflow-cpu-1"
MYSQL_CONTAINER="docker-mysql-1"
MYSQL_PWD="infini_rag_flow"
MODEL_NAME="qwen4-35b-a3b___OpenAI-API"
MODEL_MAX_TOKENS="128000"
PATCH_DIR="$(cd "$(dirname "$0")" && pwd)/patches"
ENV_FILE="$(cd "$(dirname "$0")" && pwd)/ragflow-0.22.1/docker/.env"

# ---------- 企业身份（P15 用）----------
# P15 补丁在容器内执行，企业全称/简称必须用 docker exec -e 传入容器才能生效。
# 优先级：宿主机环境变量 > 下方默认值。部署前请把默认值改成你的企业，或 export 环境变量。
COMPANY_FULL="${RAGFLOW_COMPANY_FULL:-【目标企业全称】}"
COMPANY_SHORT="${RAGFLOW_COMPANY_SHORT:-【目标企业简称】}"
if [ "$COMPANY_FULL" = "【目标企业全称】" ]; then
    log "提示：未设置企业身份，P15 将使用占位符。投标比对功能需要真实企业名。"
    log "      设置方法：export RAGFLOW_COMPANY_FULL=\"企业全称\" RAGFLOW_COMPANY_SHORT=\"企业简称\" 后重跑，"
    log "      或直接编辑本脚本下方 COMPANY_FULL / COMPANY_SHORT 默认值（见手册 0.6）。"
fi

APPLIED=0
SKIPPED=0
FAILED=0

log()  { echo "[PATCH] $1"; }
ok()   { echo "  [OK]   $1"; APPLIED=$((APPLIED+1)); }
skip() { echo "  [SKIP] $1"; SKIPPED=$((SKIPPED+1)); }
fail() { echo "  [FAIL] $1"; FAILED=$((FAILED+1)); }

# 在容器内执行补丁文件（base64 传参避免引号/换行转义问题）
# 参数：$1=补丁文件路径；$2...=额外的 docker exec -e 环境变量（可选，如 P15 传企业身份）
run_patch_file() {
    local patch_file="$1"; shift
    local b64
    b64=$(base64 -w0 "$patch_file")
    local env_args=()
    for e in "$@"; do env_args+=(-e "$e"); done
    MSYS_NO_PATHCONV=1 $DOCKER exec "${env_args[@]}" "$RAGFLOW_CONTAINER" sh -c "echo $b64 | base64 -d | python3"
}

# ---------- 0. 前置检查 ----------
log "检查容器状态..."
if ! MSYS_NO_PATHCONV=1 $DOCKER ps --format '{{.Names}}' | grep -q "^${RAGFLOW_CONTAINER}$"; then
    log "错误：容器 ${RAGFLOW_CONTAINER} 未运行"
    exit 1
fi
if [ ! -d "$PATCH_DIR" ]; then
    log "错误：补丁目录 $PATCH_DIR 不存在"
    exit 1
fi
log "容器运行中，补丁目录就绪"

# =============================================================================
# 代码补丁（P1 ~ P8）：逐个执行补丁文件
# =============================================================================
declare -A PATCHES=(
    ["p1_document_app.py"]="P1 附件上传 request.files"
    ["p2a_mindmap_import.py"]="P2a 思维导图 import truncate"
    ["p2b_mindmap_call.py"]="P2b 思维导图 __call__ 单段截断"
    ["p2c_mindmap_listkv.py"]="P2c 思维导图 _list_to_kv 容错"
    ["p2d_mindmap_process.py"]="P2d 思维导图 超时+减半重试"
    ["p3_ollama_truncate.py"]="P3  OllamaEmbed 向量化截断"
    ["p6_upload_debug.py"]="P6  上传流程调试日志"
    ["p7_upload_resilient.py"]="P7  上传流程错误容错"
    ["p8_no_retry_server_error.py"]="P8  禁止 SERVER_ERROR 重试"
    ["p9_frontend_upload_state.py"]="P9  前端上传状态保护(src)"
    ["p9b_dist_patch.py"]="P9b 前端 dist 上传状态保护"
    ["p9c_share_dist.py"]="P9c 前端 share dist 保护"
    ["p10_document_app_logging_import.py"]="P10 document_app 补 import logging"
    ["p11_aggressive_truncate.py"]="P11 OllamaEmbed 截断=1024 + 减半重试"
    ["p12_retrieval_tuning.py"]="P12 检索参数调优(解决资料检索不到)"
    ["p13_tenant_vision_model.py"]="P13 补全租户视觉/rerank模型(解决图片解析失败)"
    ["p14_stream_timeout_guard.py"]="P14 流式聊天总时长保护(防止单请求拖垮服务)"
    ["p15_anchor_company_identity.py"]="P15 锚定企业身份(解决企业指代不明)"
    ["p16_watchdog_stream.py"]="P16 流式看门狗(首chunk/总时长超时中断)"
    ["p16b_fix_watchdog_syntax.py"]="P16b 修复P16看门狗语法(必须跟在P16后)"
    ["p17_stream_error_log.py"]="P17 流式中断详细错误日志(定位真因)"
    ["p18_chunk_trace.py"]="P18 chunk级追踪日志(定位60s断流真因)"
    ["p19_qualification_query_expand.py"]="P19 检索query企业资质扩展(解决投标问题搜不到证照/财务/业绩)"
    ["p19b_fix_doc_id.py"]="P19b 修复P19合并丢失doc_id(必须跟在P19后)"
)

for pf in p1_document_app.py p2a_mindmap_import.py p2b_mindmap_call.py p2c_mindmap_listkv.py p2d_mindmap_process.py p3_ollama_truncate.py p6_upload_debug.py p7_upload_resilient.py p8_no_retry_server_error.py p9_frontend_upload_state.py p9b_dist_patch.py p9c_share_dist.py p10_document_app_logging_import.py p11_aggressive_truncate.py p12_retrieval_tuning.py p13_tenant_vision_model.py p14_stream_timeout_guard.py p15_anchor_company_identity.py p16_watchdog_stream.py p16b_fix_watchdog_syntax.py p17_stream_error_log.py p18_chunk_trace.py p19_qualification_query_expand.py p19b_fix_doc_id.py; do
    label="${PATCHES[$pf]}"
    log "$label"
    # P15 需要把企业身份传入容器（docker exec -e），其余补丁无额外环境变量
    if [ "$pf" = "p15_anchor_company_identity.py" ]; then
        RESULT=$(run_patch_file "$PATCH_DIR/$pf" "RAGFLOW_COMPANY_FULL=$COMPANY_FULL" "RAGFLOW_COMPANY_SHORT=$COMPANY_SHORT" 2>&1)
    else
        RESULT=$(run_patch_file "$PATCH_DIR/$pf" 2>&1)
    fi
    if echo "$RESULT" | grep -q "done"; then
        ok "$label"
    elif echo "$RESULT" | grep -q "already-applied"; then
        skip "$label (已存在)"
    else
        fail "$label ($RESULT)"
    fi
done

# =============================================================================
# P4：MySQL tenant_llm max_tokens 修正
# =============================================================================
log "P4  模型 max_tokens 配置修正"
CURRENT=$(MSYS_NO_PATHCONV=1 $DOCKER exec "$MYSQL_CONTAINER" mysql -uroot -p"$MYSQL_PWD" rag_flow -N -e "SELECT max_tokens FROM tenant_llm WHERE llm_name='$MODEL_NAME';" 2>/dev/null | tr -d '[:space:]')
if [ "$CURRENT" = "$MODEL_MAX_TOKENS" ]; then
    skip "P4 max_tokens=$MODEL_MAX_TOKENS (已存在)"
else
    MSYS_NO_PATHCONV=1 $DOCKER exec "$MYSQL_CONTAINER" mysql -uroot -p"$MYSQL_PWD" rag_flow -e "UPDATE tenant_llm SET max_tokens=$MODEL_MAX_TOKENS WHERE llm_name='$MODEL_NAME';" 2>/dev/null
    NEW=$(MSYS_NO_PATHCONV=1 $DOCKER exec "$MYSQL_CONTAINER" mysql -uroot -p"$MYSQL_PWD" rag_flow -N -e "SELECT max_tokens FROM tenant_llm WHERE llm_name='$MODEL_NAME';" 2>/dev/null | tr -d '[:space:]')
    if [ "$NEW" = "$MODEL_MAX_TOKENS" ]; then ok "P4 max_tokens → $MODEL_MAX_TOKENS"; else fail "P4 max_tokens 更新失败"; fi
fi

# =============================================================================
# P5：SECRET_KEY 固定化（写入 .env）
# =============================================================================
log "P5  SECRET_KEY 固定化检查"
if grep -q "^RAGFLOW_SECRET_KEY=" "$ENV_FILE" 2>/dev/null; then
    skip "P5 RAGFLOW_SECRET_KEY 已固定"
else
    NEW_KEY=$(MSYS_NO_PATHCONV=1 $DOCKER exec "$RAGFLOW_CONTAINER" python3 -c "import secrets; print(secrets.token_hex(32))" | tr -d '[:space:]')
    {
        echo ""
        echo "# 固定 SECRET_KEY：避免容器重启后随机生成新 key 导致浏览器 cookie 签名失效"
        echo "RAGFLOW_SECRET_KEY=$NEW_KEY"
    } >> "$ENV_FILE"
    ok "P5 RAGFLOW_SECRET_KEY 已写入 .env"
fi

# =============================================================================
# 重启容器使代码补丁生效
# =============================================================================
log "重启容器使补丁生效..."
MSYS_NO_PATHCONV=1 $DOCKER restart "$RAGFLOW_CONTAINER" >/dev/null 2>&1
sleep 30

if MSYS_NO_PATHCONV=1 $DOCKER ps --format '{{.Names}}\t{{.Status}}' | grep "^${RAGFLOW_CONTAINER}" | grep -q "Up"; then
    log "容器重启成功"
else
    log "警告：容器重启后状态异常，请手动检查"
fi

# =============================================================================
# 汇总
# =============================================================================
echo ""
echo "============================================"
echo "补丁应用完成"
echo "  已应用: $APPLIED"
echo "  已跳过: $SKIPPED"
echo "  失败:   $FAILED"
echo "============================================"
if [ "$FAILED" -gt 0 ]; then
    echo "有 $FAILED 个补丁失败，请检查上方日志"
    exit 1
else
    echo "所有补丁就绪，可以正常使用了"
    exit 0
fi