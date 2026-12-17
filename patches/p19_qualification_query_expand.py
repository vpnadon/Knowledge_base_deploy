# -*- coding: utf-8 -*-
"""
P19: 检索 query 企业资质扩展补丁
=================================
根因: RAGFlow 检索 query = 用户原话。用户问"企业是否可以投标"，检索词就是这几个字，
      永远搜不到"营业执照/ISO9001/财务报表"——因为用户没在问题里提到这些词。
      助手于是诚实说"知识库中未找到营业执照/财务/业绩"，但检索根本没去搜这些。

修复: 在 chat() 的 retriever.retrieval() 之后、kb_prompt() 之前，插入"企业资质多路检索扩展":
      1. 用 LLM 从用户投标问题推断需要的企业资质维度（证照/财务/业绩/人员/信用/体系认证）
      2. 生成多组检索 query（原问题 + 各资质维度 query）
      3. 对每组 query 分别检索，按 chunk_id 合并去重
      4. 合并后的 kbinfos 传给 kb_prompt

注入点: /ragflow/api/db/services/dialog_service.py 的 chat() 函数
锚点:   knowledges = kb_prompt(kbinfos, max_tokens)  (第496行)
"""
import re

TARGET = "/ragflow/api/db/services/dialog_service.py"

with open(TARGET, "r", encoding="utf-8") as f:
    src = f.read()

# ============ 1. 注入企业资质扩展函数（模块级，放在 import 之后）============
# 找一个稳定的锚点：在 "def chat(" 函数定义之前插入辅助函数
HELPER_FUNC = '''

def _expand_qualification_queries(chat_mdl, user_question, topn=6):
    """用 LLM 从用户投标问题推断需要的企业资质维度，生成多组检索 query。
    返回: list[str]，包含原问题 + 各资质维度 query。失败时返回 [user_question]。
    """
    prompt = (
        "你是投标检索助手。用户正在分析一个招标项目，需要从企业知识库中检索投标方的资质资料。\\n"
        "请根据用户的投标问题，推断检索该企业资质资料时需要的【检索关键词组合】。\\n"
        "企业知识库中通常包含: 营业执照、ISO体系认证证书(质量/环境/职业健康安全)、财务报表/审计报告、"
        "纳税与社保记录、同类项目业绩合同、中标通知书、人员资质证书、信用报告、授权委托书等。\\n\\n"
        "用户问题: {q}\\n\\n"
        "请输出 3-6 组检索关键词，每行一组，用英文逗号分隔。每组应是一个独立的检索维度。\\n"
        "第一组必须是用户原始问题的核心词。\\n"
        "只输出关键词行，不要解释。"
    ).format(q=user_question)
    try:
        resp = chat_mdl.chat(
            "You are a helpful assistant.",
            [{"role": "user", "content": prompt}],
            {"temperature": 0.1, "max_tokens": 300},
        )
        if isinstance(resp, tuple):
            resp = resp[0]
        resp = re.sub(r"^.*</think>", "", resp, flags=re.DOTALL)
        lines = [l.strip() for l in resp.split("\\n") if l.strip() and len(l.strip()) > 1]
        queries = []
        # 第一组：用户原始问题（保证招标维度不丢）
        queries.append(user_question)
        for l in lines[:topn]:
            # 去掉行首序号/破折号
            l = re.sub(r"^[\\d\\.\\-\\*\\u2022]+\\s*", "", l).strip()
            if l and l not in queries:
                queries.append(l)
        return queries if queries else [user_question]
    except Exception as e:
        logging.warning("[P19-QUAL-EXPAND] LLM expand failed: %s", e)
        return [user_question]


def _merge_kbinfos_by_chunk_id(kbinfos_list):
    """按 chunk_id 合并多路检索结果，去重，按 similarity 降序。"""
    seen = {}
    merged_chunks = []
    doc_aggs = {}
    for kbinfos in kbinfos_list:
        for ck in kbinfos.get("chunks", []):
            cid = ck.get("id") or ck.get("chunk_id")
            if cid and cid not in seen:
                seen[cid] = True
                merged_chunks.append(ck)
            elif not cid:
                merged_chunks.append(ck)
        for agg in kbinfos.get("doc_aggs", []):
            dn = agg.get("doc_name") or agg.get("docnm_kwd") or ""
            if dn:
                doc_aggs[dn] = doc_aggs.get(dn, 0) + agg.get("count", 1)
    # 按 similarity 降序
    merged_chunks.sort(key=lambda x: float(x.get("similarity", 0)), reverse=True)
    doc_aggs_list = [{"doc_name": k, "count": v} for k, v in
                     sorted(doc_aggs.items(), key=lambda x: x[1] * -1)]
    return {"total": len(merged_chunks), "chunks": merged_chunks, "doc_aggs": doc_aggs_list}

'''

# 插入位置：在 "def chat(" 之前（模块级函数）
# 找 chat 函数定义
chat_def_pattern = r"\ndef chat\("
m = re.search(chat_def_pattern, src)
if not m:
    raise RuntimeError("P19: 找不到 'def chat(' 函数定义锚点")

# 在 chat 定义前插入辅助函数
insert_pos = m.start()
src = src[:insert_pos] + HELPER_FUNC + src[insert_pos:]
print("[P19] 已注入 _expand_qualification_queries / _merge_kbinfos_by_chunk_id 辅助函数")

# ============ 2. 在 kb_prompt 之前插入多路检索扩展 ============
# 锚点: "            knowledges = kb_prompt(kbinfos, max_tokens)"
# 这是 chat() 里唯一的（第496行），chat_solo 里是不同缩进
ANCHOR = "            knowledges = kb_prompt(kbinfos, max_tokens)"
if ANCHOR not in src:
    raise RuntimeError("P19: 找不到 kb_prompt 锚点行")

EXPANSION_BLOCK = '''            # ===== P19: 企业资质多路检索扩展 =====
            # 根因: 检索 query=用户原话，搜不到企业证照/财务/业绩资料。
            # 这里用 LLM 推断资质维度，生成多组 query 分别检索，合并去重。
            try:
                _user_q = questions[-1] if questions else ""
                _qual_queries = _expand_qualification_queries(chat_mdl, _user_q)
                if len(_qual_queries) > 1:
                    _multi_kbinfos = [kbinfos]
                    for _q in _qual_queries[1:]:
                        try:
                            _rk = retriever.retrieval(
                                _q, embd_mdl, tenant_ids, dialog.kb_ids,
                                1, dialog.top_n, dialog.similarity_threshold,
                                dialog.vector_similarity_weight,
                                doc_ids=attachments, top=dialog.top_k,
                                aggs=False, rerank_mdl=rerank_mdl,
                                rank_feature=label_question(_q, kbs),
                            )
                            _multi_kbinfos.append(_rk)
                        except Exception as _e:
                            logging.warning("[P19-QUAL-EXPAND] retrieval failed for query %r: %s", _q[:40], _e)
                    kbinfos = _merge_kbinfos_by_chunk_id(_multi_kbinfos)
                    logging.info("[P19-QUAL-EXPAND] expanded %d queries -> merged %d chunks",
                                 len(_qual_queries), len(kbinfos.get("chunks", [])))
            except Exception as _e:
                logging.warning("[P19-QUAL-EXPAND] expansion skipped: %s", _e)
            # ===== P19 END =====

'''

src = src.replace(ANCHOR, EXPANSION_BLOCK + ANCHOR, 1)
print("[P19] 已在 kb_prompt 前注入多路检索扩展块")

# ============ 3. 写回 ============
with open(TARGET, "w", encoding="utf-8") as f:
    f.write(src)
print("[P19] 补丁已写入", TARGET)

# ============ 4. 语法校验 ============
import ast
try:
    ast.parse(src)
    print("[P19] ast.parse 语法校验通过")
except SyntaxError as e:
    print("[P19] !!! 语法错误:", e)
    raise

# ============ 5. continue-outside-loop 校验（P10/P16 教训）============
class ContinueChecker(ast.NodeVisitor):
    def __init__(self):
        self.loop_depth = 0
        self.errors = []
    def visit_For(self, node):
        self.loop_depth += 1
        self.generic_visit(node)
        self.loop_depth -= 1
    def visit_While(self, node):
        self.loop_depth += 1
        self.generic_visit(node)
        self.loop_depth -= 1
    def visit_Continue(self, node):
        if self.loop_depth == 0:
            self.errors.append(f"line {node.lineno}: continue outside loop")

cc = ContinueChecker()
cc.visit(ast.parse(src))
if cc.errors:
    print("[P19] !!! continue 校验失败:", cc.errors)
    raise RuntimeError("P19 continue-outside-loop")
print("[P19] continue-outside-loop 校验通过")
print("[P19] 全部校验通过 ✓")