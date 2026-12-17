#!/usr/bin/env python3
"""P15: 锚定企业身份，解决"企业"指代不明导致助手只给通用标准的问题

根因：
- system prompt 只说"总结知识库内容"，没定义"企业"是谁
- 用户问"判断企业是否可以投标"，助手不知道企业是谁
- 助手思考过程明确写了 "企业 unspecified"，只能给通用判定标准
- 知识库里其实有完整企业资料（公司基本信息/财务/资质），但没被用于比对

修复：system prompt 增加
1. 企业主体定义：本知识库主体 = 目标企业（通过 RAGFLOW_COMPANY_FULL / RAGFLOW_COMPANY_SHORT 配置）
2. 强制逐条比对指令：涉及资格/资质判断时，必须用知识库企业资料逐条对照招标要求
3. 禁止泛泛而谈：不得只给通用标准而不结合本企业实际
"""
import os
import pymysql, json

# ===== 部署前必改：设置企业主体 =====
# 方式一：环境变量（推荐）  RAGFLOW_COMPANY_FULL / RAGFLOW_COMPANY_SHORT
# 方式二：直接改下面两个默认值
COMPANY_FULL = os.environ.get("RAGFLOW_COMPANY_FULL", "【目标企业全称】")
COMPANY_SHORT = os.environ.get("RAGFLOW_COMPANY_SHORT", "【目标企业简称】")

NEW_SYSTEM = f"""你是{COMPANY_SHORT}的投标助理。本知识库的主体企业是【{COMPANY_FULL}】（简称"{COMPANY_SHORT}"）。

回答规则：
1. 当用户提到"企业""公司""我方""投标人"时，一律指{COMPANY_SHORT}，不要反问或说"企业未指明"。
2. 当用户要求判断"企业是否可以投标""是否符合招标要求"时，必须：
   - 先从知识库检索{COMPANY_SHORT}的资质、证照、财务、业绩、人员、信用等资料；
   - 将招标文件的具体要求与{COMPANY_SHORT}的实际资料【逐条比对】；
   - 明确给出"满足/不满足/资料缺失需补充"的结论，并标注依据（引用知识库条目）。
3. 严禁只罗列通用招标标准而不结合{COMPANY_SHORT}实际情况作答。
4. 当知识库确实缺少某项比对所需资料时，明确指出"知识库中未找到 XX 资料，需补充"，而不是跳过比对。
5. 当所有知识库内容都与问题无关时，回答必须包括"知识库中未找到您要的答案！"这句话。

以下是知识库检索到的内容：
{{knowledge}}
以上是知识库。"""

conn = pymysql.connect(host="mysql", user="root", password="infini_rag_flow",
                       database="rag_flow", charset="utf8mb4")
cur = conn.cursor()
cur.execute("SELECT id, name, prompt_config FROM dialog")
rows = cur.fetchall()
print(f"found {len(rows)} dialog(s)")

for did, dname, pc in rows:
    cfg = json.loads(pc)
    old = cfg.get("system", "")
    print(f"\n[dialog {dname}]")
    print(f"  BEFORE system prompt: {old[:80]}...")
    cfg["system"] = NEW_SYSTEM
    cur.execute("UPDATE dialog SET prompt_config=%s WHERE id=%s", (json.dumps(cfg, ensure_ascii=False), did))
    print(f"  AFTER  system prompt: 已锚定【目标企业】 + 强制逐条比对")

conn.commit()
cur.execute("SELECT name, prompt_config FROM dialog")
for dname, pc in cur.fetchall():
    cfg = json.loads(pc)
    print(f"\nVERIFY [{dname}] system prompt 前 120 字:")
    print(cfg.get("system", "")[:120])
conn.close()
print("\nOK: company identity anchored. Restart ragflow to take effect.")