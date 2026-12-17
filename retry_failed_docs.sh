#!/usr/bin/env bash
# 批量重试解析失败的文档
# 用法: ./retry_failed_docs.sh [知识库名关键词]
#   不传参数 = 重试所有库的失败文档
#   传关键词 = 只重试名字含该关键词的知识库（如 "企业"）
set -uo pipefail

CONTAINER="${CONTAINER:-docker-ragflow-cpu-1}"
MYSQL="${MYSQL:-docker-mysql-1}"
KB_FILTER="${1:-}"

echo "=== 解析失败文档批量重试 ==="
echo "容器: $CONTAINER"
echo "过滤: ${KB_FILTER:-（全部知识库）}"
echo

# 1. 统计失败文档
if [ -n "$KB_FILTER" ]; then
    FAIL_LIST=$(docker exec "$MYSQL" mysql --default-character-set=utf8mb4 -N -uroot -pinfini_rag_flow rag_flow -e "
        SELECT CONCAT(d.id, '|', d.name) FROM document d
        JOIN knowledgebase k ON d.kb_id = k.id
        WHERE d.progress = -1 AND k.name LIKE '%$KB_FILTER%';" 2>/dev/null)
else
    FAIL_LIST=$(docker exec "$MYSQL" mysql --default-character-set=utf8mb4 -N -uroot -pinfini_rag_flow rag_flow -e "
        SELECT CONCAT(id, '|', name) FROM document WHERE progress = -1;" 2>/dev/null)
fi

if [ -z "$FAIL_LIST" ]; then
    echo "[OK] 没有解析失败的文档，无需重试"
    exit 0
fi

COUNT=$(echo "$FAIL_LIST" | wc -l)
echo "发现 $COUNT 个失败文档："
echo "$FAIL_LIST" | while IFS='|' read -r id name; do
    echo "  - $name"
done
echo

# 2. 逐个重置状态并重新触发解析
echo "=== 开始重试 ==="
OK=0; FAIL=0
while IFS='|' read -r id name; do
    # 重置 progress 为 0，清空错误信息，让任务重新进入队列
    docker exec "$MYSQL" mysql -uroot -pinfini_rag_flow rag_flow -e "
        UPDATE document SET progress=0, progress_msg='', chunk_num=0, token_num=0
        WHERE id='$id';" 2>/dev/null
    if [ $? -eq 0 ]; then
        echo "  [RESET] $name"
        OK=$((OK+1))
    else
        echo "  [FAIL-RESET] $name"
        FAIL=$((FAIL+1))
    fi
done <<< "$FAIL_LIST"

echo
echo "=== 重置完成: 成功 $OK, 失败 $FAIL ==="
echo
echo "注意：RAGFlow 的任务队列需要重新提交解析请求才会真正重跑。"
echo "推荐做法：在 Web 页面「文档管理」中勾选这些文档 → 点击「重新解析」"
echo "或调用 API: POST /api/v1/documents/{doc_id}/run"
echo
echo "等待任务执行...（60秒后可查看结果）"
sleep 60
echo
echo "=== 当前失败文档数 ==="
docker exec "$MYSQL" mysql --default-character-set=utf8mb4 -N -uroot -pinfini_rag_flow rag_flow -e "
    SELECT CONCAT('剩余失败: ', COUNT(*)) FROM document WHERE progress = -1;" 2>/dev/null