# RAGFlow v0.22.1 企业投标知识库部署方案手册

> 适用环境：Windows 10/11 + Docker Desktop + WSL2
> 业务场景：【目标企业全称】投标文档分析知识库
> 版本：RAGFlow v0.22.1（CPU 版）
> 文档更新：2026-12-15

---

## 目录

- [部署前必读：小白最容易踩的 8 个坑](#部署前必读小白最容易踩的-8-个坑)
0. [从零部署（GitHub 全新部署指引）](#〇从零部署github-全新部署指引)
1. [部署架构总览](#一部署架构总览)
2. [环境要求](#二环境要求)
3. [首次部署完整步骤](#三首次部署完整步骤)
4. [补丁体系说明（24 个补丁）](#四补丁体系说明)
5. [一键补丁脚本使用方法](#五一键补丁脚本使用方法)
6. [日常运维操作](#六日常运维操作)
7. [电脑重启 / 容器重启 / 容器重建处理](#七电脑重启--容器重启--容器重建处理)
8. [故障排查手册](#八故障排查手册)
9. [备份与恢复](#九备份与恢复)
10. [附录：关键配置速查](#十附录关键配置速查)

---

## 部署前必读：小白最容易踩的 8 个坑

> 正式动手前，先把这一节读完。下面每一条都是实际部署中真实卡住过新人的点。

| # | 坑 | 后果 | 怎么避开 |
|---|----|------|----------|
| 1 | **WSL2 没启用 / 没装** | Docker Desktop 起不来，或 ES 容器一启动就崩 | 装 Docker Desktop 时勾选 WSL2；管理员 PowerShell 执行 `wsl --install`（见步骤 1） |
| 2 | **`.wslconfig` 没配 `vm.max_map_count=262144`** | ES 容器反复重启、Web 一直 502 | 把仓库里 `wslconfig` 复制到 `C:\Users\<你>\.wslconfig`，`wsl --shutdown` 后重启 Docker（见步骤 1b） |
| 3 | **Docker 镜像加速没配** | 拉取 RAGFlow/ES/MySQL 镜像超时失败 | 按步骤 1a 配 `daemon.json` 镜像加速 |
| 4 | **80 端口被占用**（如 IIS、 Skype、其他 Web 服务） | RAGFlow Web 起不来 | 关掉占用 80 的程序，或改 `.env` 里 `SVR_WEB_HTTP_PORT` 为其他端口 |
| 5 | **GitHub / 阿里云访问慢或被墙** | 下载源码包、调 API 失败 | 源码包用国内镜像下载；API 需能访问 `dashscope.aliyuncs.com` |
| 6 | **Ollama 没设 `OLLAMA_HOST=0.0.0.0`** | 容器连不上宿主机 Ollama，向量化全失败 | Ollama 环境变量设 `OLLAMA_HOST=0.0.0.0:11434`（见步骤 7.1 说明） |
| 7 | **企业身份没配置** | 助手不知道"企业"是谁，投标比对失效 | 跑 P15 前设 `RAGFLOW_COMPANY_FULL/SHORT`（见 0.6 与步骤 9） |
| 8 | **容器重建后忘了打补丁** | 上传/检索/流式各种报错全回来了 | 重建容器后必须重跑 `apply_all_patches.sh`（见第七章） |

**一句话流程**：装 Docker+WSL2 → 配 `.wslconfig`/镜像加速 → 装 Ollama+bge-m3 → 下载 RAGFlow 源码包 → 配 `.env` → 启动 → 配模型 → 传文档 → **打补丁** → 验证。

**卡住了怎么办**：直接跳到 [第八章 故障排查手册](#八故障排查手册)，按症状查。

---

## 〇、从零部署（GitHub 全新部署指引）

> 本章面向**第一次拿到本仓库、准备在一台全新 Windows 机器上部署**的使用者。
> 已有可运行环境、只需恢复补丁的用户，可直接跳到 [第三章 首次部署完整步骤](#三首次部署完整步骤) 的步骤 9。

### 0.1 本仓库包含什么 / 不包含什么

| 包含 | 说明 |
|------|------|
| `RAGFlow部署方案手册.md` | 本手册（完整部署教程 + 补丁说明 + 故障排查） |
| `patches/` | 全部 24 个补丁文件 + 验证脚本 + 诊断脚本 |
| `apply_all_patches.sh` | 一键补丁脚本（重建容器后必跑） |
| `deploy_ragflow.ps1` | 一键部署脚本（首次部署用） |
| `start_all_services.cmd` | 一键启动脚本（日常开机用） |
| `retry_failed_docs.sh` | 失败文档批量重试工具 |
| `wslconfig` / `daemon.json` | WSL2 与 Docker 镜像加速配置模板 |
| `batch_upload.py` / `create_sensitive_kb.py` / `step5_ragflow_sync.py` | 批量上传/知识库同步辅助脚本 |

| **不包含**（需自行获取） | 获取方式 |
|------|------|
| RAGFlow v0.22.1 源码包 `ragflow-v0.22.1.zip`（约 48MB） | GitHub 官方仓库 [infiniflow/ragflow](https://github.com/infiniflow/ragflow) 的 v0.22.1 tag 下载，或国内镜像 |
| 各服务的 Docker 镜像 | 部署时由 `docker compose` 自动拉取（已配置国内镜像加速） |
| Ollama 与 bge-m3 模型 | [ollama.com](https://ollama.com) 安装，`ollama pull bge-m3` |
| 阿里云百炼 API Key | 百炼控制台自行申请 |

> 之所以不上传 RAGFlow 源码包：它是官方开源代码（体积大），直接引用官方版本更利于后续升级与核对。

### 0.2 部署前置检查清单

开始之前逐项确认：

- [ ] Windows 10/11，支持 WSL2
- [ ] 内存 ≥ 16GB（推荐 32GB，Elasticsearch 占用较大）
- [ ] 磁盘剩余 ≥ 50GB（SSD 更佳）
- [ ] 能访问 GitHub（拉取源码包）或已备好国内镜像
- [ ] 已申请阿里云百炼 API Key（聊天/视觉/重排模型）
- [ ] 管理员权限（安装 Docker Desktop、修改系统配置）

### 0.3 部署总流程一览

```
① 克隆本仓库 → ② 下载并解压 RAGFlow 源码包 → ③ 安装 Docker Desktop + WSL2（配镜像加速/.wslconfig）
→ ④ 安装 Ollama + bge-m3 → ⑤ 配置 .env（含 SECRET_KEY / 企业身份）→ ⑥ 启动基础服务
→ ⑦ 启动 RAGFlow 主服务 → ⑧ 登录并配置 AI 模型 → ⑨ 创建知识库并上传文档
→ ⑩ 应用补丁 apply_all_patches.sh → ⑪ 验证
```

其中 ③~⑧ 的详细命令见 [第三章](#三首次部署完整步骤)，⑩⑪ 见 [第五章](#五一键补丁脚本使用方法) 与步骤 10。下面只补齐「克隆仓库」和「准备源码包」这两个本仓库特有的步骤。

### 0.4 第一步：克隆本仓库

```bash
# 方式一：HTTPS 克隆
git clone https://github.com/vpnadon/Knowledge_base_deploy.git

# 方式二：下载 ZIP（无需 git）
# 打开仓库页面 → Code → Download ZIP，解压到任意目录
```

克隆后得到本仓库根目录，下文记作 `<部署目录>`。建议放在路径不含中文和空格的位置，例如 `D:\ragflow_deploy`。

### 0.5 第二步：下载并解压 RAGFlow 源码包

本仓库不含 RAGFlow 官方源码，需自行下载 **v0.22.1** 版本：

```bash
# 方式一：从 GitHub 官方仓库下载（需能访问 GitHub）
#   打开 https://github.com/infiniflow/ragflow/releases/tag/v0.22.1
#   下载 Source code (zip)，重命名为 ragflow-v0.22.1.zip

# 方式二：国内镜像（如 GitHub 访问慢）
#   在 Gitee 搜索 ragflow 镜像，或联系管理员获取 ragflow-v0.22.1.zip
```

下载完成后，将 `ragflow-v0.22.1.zip` 放到 `<部署目录>` 根目录，然后解压：

```bash
cd <部署目录>
# Windows 自带解压，或用 7-Zip
tar -xf ragflow-v0.22.1.zip        # 得到 ragflow-0.22.1/ 目录
# 确认关键文件存在
ls ragflow-0.22.1/docker/docker-compose.yml
ls ragflow-0.22.1/docker/docker-compose-base.yml
```

解压后 `<部署目录>` 应同时包含本仓库的脚本（`apply_all_patches.sh` 等）和 `ragflow-0.22.1/` 源码目录。

### 0.6 第三步：配置企业身份（投标分析必备）

本知识库用于**投标文档分析**，需要让助手知道"企业"是谁。补丁 P15 会把企业主体写入对话的 system prompt。

> **注意**：P15 补丁是通过 `docker exec` 在 **RAGFlow 容器内部**执行的，因此企业身份必须在**容器内**生效。下面两种方式都可行，推荐方式一。

**方式一：修改补丁默认值后运行（推荐，最简单）**

直接编辑 `patches/p15_anchor_company_identity.py` 顶部两个默认值：

```python
COMPANY_FULL = os.environ.get("RAGFLOW_COMPANY_FULL", "这里填企业全称")
COMPANY_SHORT = os.environ.get("RAGFLOW_COMPANY_SHORT", "这里填企业简称")
```

例如改成 `COMPANY_FULL = "XX科技有限公司"`、`COMPANY_SHORT = "XX科技"`，然后正常执行步骤 9 的 `apply_all_patches.sh` 即可。

**方式二：容器内环境变量（不改补丁文件）**

如果你希望通过环境变量注入企业身份，需要把变量传进容器运行 P15：

```bash
# 手动在容器内设置并执行 P15（容器名以实际为准）
docker exec -e RAGFLOW_COMPANY_FULL="XX科技有限公司" \
           -e RAGFLOW_COMPANY_SHORT="XX科技" \
           docker-ragflow-cpu-1 \
           python3 /path/to/p15_anchor_company_identity.py
```

> 仅在宿主机 `export` 或 `setx` 设置变量是**不够**的——`docker exec` 默认不会把宿主机环境变量带进容器，必须用 `-e` 显式传入（方式二），或干脆改默认值（方式一）。

> 不配置的话，P15 会使用占位符"【目标企业全称】"，助手将无法正确识别企业主体，投标比对会失效。

### 0.7 第四步：配置敏感凭据（不要提交到 git）

以下凭据**只放在本地文件**，切勿写入会上传的内容：

| 凭据 | 存放位置 | 获取方式 |
|------|----------|----------|
| `RAGFLOW_SECRET_KEY` | `<部署目录>\ragflow-0.22.1\docker\.env` | 部署脚本自动生成，或 `python -c "import secrets;print(secrets.token_hex(32))"` |
| 阿里云百炼 API Key | Web UI 模型配置（存于 MySQL `tenant_llm`） | 百炼控制台申请 |
| RAGFlow API Key | `batch_upload.py` / `create_sensitive_kb.py` 的 `KEY` 变量 | Web UI 右上角头像 → API → 新建令牌 |

`batch_upload.py` 和 `create_sensitive_kb.py` 中的 `KEY = "YOUR_RAGFLOW_API_KEY"` 需替换为你自己的 RAGFlow API Key 才能使用（仅在你需要批量上传文档时才用得到）。

> **关于批量上传辅助脚本（小白可跳过）**：`batch_upload.py`、`create_sensitive_kb.py`、`step5_ragflow_sync.py` 是**可选**的批量处理工具，适合文档量大、需要脚本化上传/注入元数据的场景。普通用户直接用 Web UI 上传文档即可（见步骤 8），**不需要这些脚本**。
> 若要使用，注意它们内部写死了资料目录路径（如 `D:\RAG\corpus`、`D:\RAG\manifest.jsonl`），**必须先改成你自己的资料目录**才能运行。脚本顶部都有 `CORPUS` / `MANIFEST` 等路径常量，按注释修改即可。

### 0.8 下一步

完成 0.4~0.7 后，回到 [第三章 首次部署完整步骤](#三首次部署完整步骤) 从步骤 1 开始逐项执行。

---

## 一、部署架构总览

### 1.1 系统架构图

```
┌─────────────────────────────────────────────────────────────────┐
│  浏览器 (http://localhost)                                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP 80/443
┌────────────────────────────▼────────────────────────────────────┐
│  Docker Desktop (WSL2 后端)                                       │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │  docker-ragflow-cpu-1  (RAGFlow 主服务, 端口 80/443/9380)     │ │
│  │    ├── nginx (反向代理)                                       │ │
│  │    ├── ragflow_server.py (Quart Web 服务, 单进程)             │ │
│  │    └── task_executor (文档解析/向量化任务)                     │ │
│  └──────────┬──────────┬──────────┬──────────┬─────────────────┘ │
│             │          │          │          │                    │
│  ┌──────────▼──┐ ┌─────▼────┐ ┌──▼───────┐ ┌▼─────────┐          │
│  │ docker-     │ │ docker-  │ │ docker-  │ │ docker-  │          │
│  │ mysql-1     │ │ es01-1   │ │ minio-1  │ │ redis-1  │          │
│  │ MySQL 8.0.39│ │ ES 8.11.3│ │ 对象存储 │ │ Valkey   │          │
│  │ 端口 5455   │ │ 端口 1200│ │ 9000/9001│ │ 6379     │          │
│  └─────────────┘ └──────────┘ └──────────┘ └──────────┘          │
└─────────────────────────────────────────────────────────────────┘
                             │
              ┌──────────────┴──────────────┐
              │  外部 AI 服务（容器外）        │
              │  ├── Ollama (localhost:11434) │
              │  │   └── bge-m3 向量化模型     │
              │  └── 阿里云百炼 API            │
              │      (聊天/视觉/重排模型)      │
              └─────────────────────────────┘
```

### 1.2 组件职责

| 组件 | 容器名 | 镜像 | 端口 | 职责 |
|------|--------|------|------|------|
| RAGFlow 主服务 | `docker-ragflow-cpu-1` | `infiniflow/ragflow:v0.22.1` | 80/443/9380-9382 | Web UI + API + 文档解析 |
| MySQL | `docker-mysql-1` | `mysql:8.0.39` | 5455→3306 | 业务数据（知识库/文档/对话/模型配置） |
| Elasticsearch | `docker-es01-1` | `elasticsearch:8.11.3` | 1200→9200 | 全文检索 + 向量检索 |
| MinIO | `docker-minio-1` | `pgsty/silo:latest` | 9000/9001 | 原始文件对象存储 |
| Redis (Valkey) | `docker-redis-1` | `valkey/valkey:8` | 6379 | 任务队列 + 缓存 |
| Ollama（宿主机） | — | — | 11434 | bge-m3 向量化模型推理 |

### 1.3 数据流

```
用户上传文档 → MinIO 存原件 → task_executor 解析分块
  → Ollama bge-m3 向量化 → 存入 Elasticsearch
  → 用户提问 → 混合检索(BM25+向量) → LLM 生成回答 → SSE 流式返回
```

---

## 二、环境要求

### 2.1 硬件要求

| 项目 | 最低配置 | 推荐配置 |
|------|----------|----------|
| CPU | 4 核 | 8 核+ |
| 内存 | 16 GB | 32 GB（ES 需要大量内存） |
| 磁盘 | 50 GB SSD | 100 GB+ SSD |
| GPU | 不需要（CPU 版） | — |

### 2.2 软件要求

| 软件 | 版本要求 | 用途 |
|------|----------|------|
| Windows 10/11 | 支持 WSL2 | 操作系统 |
| Docker Desktop | 4.x+ | 容器运行时 |
| WSL2 | 已启用 | Docker 后端 |
| Ollama | 最新版 | 本地向量化模型 |
| bge-m3 模型 | latest | 中文向量化（1024 维） |

### 2.3 网络要求

- 能访问阿里云百炼 API（`dashscope.aliyuncs.com`）
- Ollama 服务运行在宿主机 `localhost:11434`（容器通过 `host.docker.internal` 访问）

---

## 三、首次部署完整步骤

### 步骤 1：安装 Docker Desktop 并启用 WSL2

1. 下载安装 [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/)
2. 设置 → General → 勾选 "Use WSL 2 based engine"
3. 设置 → General → 勾选 "Start Docker Desktop when you sign in"（开机自启）
4. 重启电脑使 WSL2 生效

#### 1a. 配置 Docker 镜像加速器（国内必需）

不配镜像加速，拉取 RAGFlow/ES/MySQL 镜像会超时失败。

编辑 Docker Desktop 配置：设置 → Docker Engine，加入以下内容（或编辑 `C:\Users\<用户名>\.docker\daemon.json`）：

```json
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://dockerproxy.com",
    "https://docker.mirrors.ustc.edu.cn"
  ]
}
```

点击 "Apply & Restart" 使配置生效。

> 本部署目录中已备有 `daemon.json` 模板，可直接复制使用。

#### 1b. 配置 .wslconfig（Elasticsearch 硬性要求，必做）

**Elasticsearch 要求 `vm.max_map_count >= 262144`**，WSL2 默认值远低于此，不配置则 ES 容器启动即崩溃。

将部署目录下的 `wslconfig` 模板复制到用户目录 `C:\Users\<用户名>\.wslconfig`：

```ini
[wsl2]
memory=16GB
processors=8
swap=4GB
kernelCommandLine = "sysctl.vm.max_map_count=262144"
localhostForwarding=true
```

复制后执行 `wsl --shutdown` 并重启 Docker Desktop 使配置生效。

**验证命令**（ES 容器启动后执行）：
```bash
docker exec docker-es01-1 sysctl vm.max_map_count
# 必须输出 vm.max_map_count = 262144，否则 ES 无法正常运行
```

> 配好 `.wslconfig` 并重启后，ES 容器内 `vm.max_map_count` 应为 262144。若小于此值，ES 会崩溃，务必先确认这一步。

### 步骤 2：安装 Ollama 并拉取向量化模型

```bash
# 安装 Ollama（如未安装）
# 从 https://ollama.com/download 下载安装

# 拉取 bge-m3 模型（中文向量化，1024 维）
ollama pull bge-m3

# 验证模型可用
curl http://localhost:11434/api/tags
# 应看到 bge-m3:latest
```

### 步骤 3：准备部署目录

部署目录结构（克隆本仓库 + 解压 RAGFlow 源码包后的样子）：

```
<部署目录>/                # 本仓库克隆到本地的根目录，下文命令均以此为基准
├── apply_all_patches.sh          # 一键补丁脚本（核心，重建容器后必跑）
├── deploy_ragflow.ps1            # 一键部署脚本（首次部署用，6 步自动化）
├── start_all_services.cmd        # 一键启动脚本（日常开机启动用，双击运行）
├── wslconfig                     # WSL2 配置模板（需复制到 C:\Users\<用户名>\.wslconfig）
├── daemon.json                   # Docker 镜像加速模板（需合并到 Docker Engine 配置）
├── patches/                      # 24 个补丁文件
│   ├── p1_document_app.py
│   ├── p2a~p2d_mindmap_*.py
│   ├── p3_ollama_truncate.py
│   ├── p6~p8_upload_*.py
│   ├── p9~p9d_frontend_*.py
│   ├── p10~p19b_*.py
│   └── verify_p16/p19/p19b.py   # 验证脚本
├── retry_failed_docs.sh          # 失败文档批量重试工具
├── ragflow-v0.22.1.zip           # RAGFlow 源码压缩包
├── ragflow-0.22.1/               # RAGFlow 源码包（已解压）
│   └── docker/
│       ├── .env                  # 环境变量配置（含 SECRET_KEY）
│       ├── docker-compose.yml    # 主服务编排
│       ├── docker-compose-base.yml  # 基础服务编排
│       └── service_conf.yaml.template
└── RAGFlow部署方案手册.md         # 本手册
```

#### 三个辅助脚本的用途区分

| 脚本 | 用途 | 使用时机 |
|------|------|----------|
| `deploy_ragflow.ps1` | 一键部署（检查环境→写 .env→校验 max_map_count→启动容器栈→等待就绪） | **首次部署**时运行 |
| `start_all_services.cmd` | 一键启动（Ollama→Docker Desktop→拉起容器栈） | **日常开机**时双击运行 |
| `apply_all_patches.sh` | 应用 24 个补丁 + 修 MySQL 配置 + 固定 SECRET_KEY | **重建容器后**必跑 |

### 步骤 4：配置 .env 环境变量

文件位置：`<部署目录>\ragflow-0.22.1\docker\.env`

关键配置项（可直接使用 `.env.example` 模板，内容如下；按你机器内存/端口适当调整）：

```ini
# 文档引擎
DOC_ENGINE=elasticsearch
DEVICE=cpu
COMPOSE_PROFILES=elasticsearch,cpu

# Elasticsearch
ES_HOST=es01
ES_PORT=1200
ELASTIC_PASSWORD=infini_rag_flow
STACK_VERSION=8.11.3

# MySQL
MYSQL_HOST=mysql
MYSQL_DBNAME=rag_flow
MYSQL_PORT=5455
MYSQL_PASSWORD=infini_rag_flow

# MinIO
MINIO_HOST=minio
MINIO_PORT=9000
MINIO_USER=rag_flow
MINIO_PASSWORD=infini_rag_flow

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=infini_rag_flow

# RAGFlow 服务端口
SVR_WEB_HTTP_PORT=80
SVR_WEB_HTTPS_PORT=443
SVR_HTTP_PORT=9380

# 镜像源（国内加速）
RAGFLOW_IMAGE=swr.cn-north-4.myhuaweicloud.com/infiniflow/ragflow:v0.22.1
HF_ENDPOINT=https://hf-mirror.com

# 固定 SECRET_KEY（防止容器重启后 cookie 失效）
RAGFLOW_SECRET_KEY=在此填入64位十六进制密钥(由部署脚本自动生成)
```

### 步骤 4b：（可选）使用一键部署脚本

如果是全新机器首次部署，可以直接运行一键部署脚本，它会自动完成步骤 4-6：

```powershell
powershell -ExecutionPolicy Bypass -File <部署目录>\deploy_ragflow.ps1
```

脚本执行 6 个步骤：
1. 检查 Docker 与 Compose 版本
2. 准备 RAGFlow 仓库（解压 zip）
3. 写入本机调优 .env（华为云镜像 / 12GiB 内存上限 / HF 国内镜像）
4. 校验 `vm.max_map_count`（Elasticsearch 硬要求 262144）
5. 启动容器栈（首次会拉取数 GB 镜像，请耐心等待）
6. 等待服务就绪

> 注意：脚本运行后仍需手动执行步骤 9（应用补丁）和步骤 10（验证）。

### 步骤 5：启动基础服务（MySQL/ES/MinIO/Redis）

```bash
cd <部署目录>\ragflow-0.22.1\docker

# 启动基础服务
docker compose -f docker-compose-base.yml --profile elasticsearch up -d

# 等待所有服务健康（首次启动 ES 初始化需 2-5 分钟）
docker ps
# 确认 mysql/es01/minio/redis 都是 healthy 状态
```

> **重要提示**：Elasticsearch 首次启动需要 2-5 分钟初始化索引。期间 Web 页面可能短暂返回 502，这是正常现象，等待分钟后刷新即可。若 ES 容器反复重启，请检查步骤 1b 的 `vm.max_map_count` 是否配置正确。

### 步骤 6：启动 RAGFlow 主服务

```bash
cd <部署目录>\ragflow-0.22.1\docker

# 启动 RAGFlow（CPU 版）
docker compose --profile cpu up -d ragflow-cpu

# 等待启动完成（约 30-60 秒）
docker logs -f docker-ragflow-cpu-1
# 看到 "RAGFlow server is running" 后 Ctrl+C

# 验证服务
curl http://localhost/
# 应返回 HTTP 200
```

### 步骤 7：登录并配置 AI 模型

**7.0 首次登录（前置条件）**

配置模型前必须先有管理员账号。打开 http://localhost：
- **全新部署**：首次访问会引导你注册第一个账号（自动成为管理员），用你常用的邮箱注册即可
- 登录后右上角头像 → 可修改密码

> API Key 等敏感配置存储在 MySQL 的 `tenant_llm.api_key` 字段中，**不要**写入 .env 或手册文档。

**7.1 设置 → 模型提供商 → 添加 Ollama**
- 类型：embedding
- 模型：bge-m3
- Base URL：`http://host.docker.internal:11434`
- API Key：留空（Ollama 本地服务无需 Key）

**7.2 设置 → 模型提供商 → 添加 OpenAI-API-Compatible（阿里云百炼）**
- API Base：`https://dashscope.aliyuncs.com/compatible-mode/v1`
- API Key：（你的阿里云百炼 Key，在百炼控制台获取）
- 添加以下模型：
  - `qwen4-35b-a3b___OpenAI-API`（聊天主模型，**max_tokens 必须设为 128000**，默认 8192 会导致长文档分析失败，见补丁 P4）
  - `qwen-vl-plus`（视觉模型，用于解析 png/jpg/tif 图片文档，见补丁 P13）
  - `gte-rerank`（重排模型，提升检索精度）
  - `text-embedding-v2/v3/v4`（备用向量化）

> **模型名以你实际开通的为准**：上面的 `qwen4-35b-a3b___OpenAI-API` 是本部署使用的聊天模型示例。若你的百炼账号开通的是其他模型（如 `qwen-plus`、`qwen-max`、`qwen-turbo`），请把模型名换成你实际可用的，并在 7.3 默认模型里同步修改。RAGFlow 添加模型时模型名会自动带 `___OpenAI-API` 后缀，属正常现象。

**7.3 设置 → 默认模型**
- 聊天模型：`qwen4-35b-a3b___OpenAI-API@OpenAI-API-Compatible`
- 向量化模型：`bge-m3@Ollama`
- 视觉模型：`qwen-vl-plus`
- 重排模型：`gte-rerank`

> 若通过 Web UI 配置后仍报错 `Model(@None) not authorized`，说明 `tenant.img2txt_id` 未绑定，运行补丁脚本 P13 可自动修复。

### 步骤 8：创建知识库并上传文档

**8.1 创建知识库**
- 建议建两个知识库分开管理：
  - `企业知识库`：企业资质/证照/业绩/人员等公开资料
  - `敏感资料库`：财务数据/子公司信息等敏感资料（可单独控制访问）
- 知识库创建后 RAGFlow 会自动生成 kb_id，**你无需关心具体 ID**，后续补丁脚本会自动读取库内配置

**8.2 上传文档**
- 支持格式：PDF、DOCX、XLSX、CSV、PNG、JPG、TIF、PPTX
- 上传后自动解析分块 + 向量化入库
- 在「文档管理」页面查看解析状态

**8.3 创建聊天助手**
- 助手名称：`测试`
- 绑定知识库：企业知识库 + 敏感资料库
- 聊天模型：`qwen4-35b-a3b___OpenAI-API`
- 检索参数（重要，见补丁 P12）：
  - 相似度阈值：0.05
  - 向量相似度权重：0.7
  - Top N：16

### 步骤 9：应用补丁（关键步骤）

```bash
cd <部署目录>
bash apply_all_patches.sh
```

脚本会自动：
1. 检查容器状态
2. 逐个应用 24 个补丁（幂等，已打的跳过）
3. 修正 MySQL 配置（max_tokens/检索参数/视觉模型）
4. 固定 SECRET_KEY
5. 重启容器使补丁生效

**预计耗时：2-3 分钟**

### 步骤 10：验证部署

```bash
# 1. 服务健康检查
curl -s -o /dev/null -w "%{http_code}" http://localhost/
# 应返回 200

# 2. 验证补丁在位
docker exec docker-ragflow-cpu-1 grep -c "P19-QUAL-EXPAND" /ragflow/api/db/services/dialog_service.py
# 应返回 4

# 3. 验证检索正常
# 在 Web UI 中提问："ISO9001 认证证书"
# 应召回证书文档

# 4. 验证投标分析
# 上传招标文件，提问："根据知识库判断企业是否可以投标"
# 助手应检索到营业执照/ISO证书/财务报表并逐条比对
```

---

## 四、补丁体系说明

### 4.1 补丁分类总览

| 类别 | 补丁编号 | 解决的问题 | 存储位置 |
|------|----------|-----------|----------|
| 上传修复 | P1, P6-P8, P9-P9d | 附件上传报错、输入框卡死 | 容器代码 |
| 思维导图 | P2a-P2d | 思维导图生成超限/崩溃 | 容器代码 |
| 向量化 | P3, P11 | bge-m3 输入超限（核心） | 容器代码 |
| 模型配置 | P4, P13 | max_tokens 错误、视觉模型缺失 | MySQL |
| 安全 | P5 | SECRET_KEY 随机化导致 cookie 失效 | .env 文件 |
| 检索调优 | P12 | 检索参数过严导致搜不到 | MySQL |
| 流式保护 | P14, P16, P16b, P17, P18 | 流式聊天卡死/中断 | 容器代码 |
| 企业身份 | P15 | 助手不知道"企业"是谁 | MySQL |
| 检索扩展 | P19, P19b | 投标问题搜不到企业证照/财务/业绩 | 容器代码 |

### 4.2 各补丁详解

#### P1：附件上传 request.files 修复
- **文件**：`/ragflow/api/apps/document_app.py`
- **问题**：Quart 框架 bug，`request.file` 应为 `request.files`
- **影响**：不修则所有附件上传失败

#### P2a-P2d：思维导图解析修复
- **文件**：`/ragflow/graphrag/general/mind_map_extractor.py`
- **问题**：
  - P2a：缺少 `truncate` import
  - P2b：单段超长不截断，整段塞给模型爆上下文
  - P2c：`_list_to_kv` 遇到 list 类型的 key 报 `unhashable type`
  - P2d：`_process_document` 无超时保护，请求挂起导致输入框永久禁用
- **影响**：不修则上传 .doc/.docx 附件时思维导图崩溃、输入框卡死

#### P3：OllamaEmbed 向量化截断
- **文件**：`/ragflow/rag/llm/embedding_model.py`
- **问题**：`OllamaEmbed.encode` 没有截断逻辑，超长文本直接塞给 bge-m3 报 500
- **修复**：加 `truncate(txt, 2048)` 按 token 截断
- **影响**：不修则所有文档向量化失败

#### P4：模型 max_tokens 修正
- **位置**：MySQL `tenant_llm` 表
- **问题**：`qwen4-35b-a3b` 的 max_tokens 配置为 8192，实际模型支持 128000
- **修复**：`UPDATE tenant_llm SET max_tokens=128000`
- **影响**：不修则聊天上下文被截断到 8192，长文档分析失败

#### P5：SECRET_KEY 固定化
- **文件**：`.env`
- **问题**：容器重启后 SECRET_KEY 随机变化 → 浏览器 cookie 签名失效 → 401 → 输入框卡死
- **修复**：在 `.env` 中固定 `RAGFLOW_SECRET_KEY`
- **影响**：不修则每次重启容器后需重新登录

#### P6-P8：上传流程调试/容错/禁重试
- **文件**：`/ragflow/api/apps/document_app.py`
- **问题**：上传失败时错误信息不明确、SERVER_ERROR 被无限重试
- **修复**：加调试日志、错误容错、禁止 500 重试

#### P9-P9d：前端上传状态保护
- **文件**：前端 dist 编译产物
- **问题**：上传异常时状态永远停在 'uploading'，输入框永久禁用
- **修复**：用 Promise.catch 包装上传调用，异常时释放状态
- **影响**：不修则上传失败后输入框卡死，只能刷新页面

#### P10：document_app 补 import logging
- **文件**：`/ragflow/api/apps/document_app.py`
- **问题**：P7 的异常处理用了 `logging.error` 但文件没 import logging → NameError
- **影响**：不修则上传报错时显示 NameError 而非真实错误

#### P11：OllamaEmbed 激进截断 + 减半重试
- **文件**：`/ragflow/rag/llm/embedding_model.py`
- **问题**：P3 的 truncate(2048) 对密集中文内容仍超限（bge-m3 实际限制约 3000 token）
- **修复**：truncate 降到 1024 + 失败自动减半重试（1024→512→256）
- **影响**：不修则密集表格/编号内容向量化失败

#### P12：检索参数调优
- **位置**：MySQL `dialog` 表
- **问题**：默认 `similarity_threshold=0.2` 太严，BM25 分时混合得分被过滤
- **修复**：`similarity_threshold=0.05, vector_similarity_weight=0.7, top_n=16`
- **影响**：不修则大部分文档检索不到

#### P13：补全租户视觉/rerank 模型
- **位置**：MySQL `tenant` 表
- **问题**：`tenant.img2txt_id` 为空 → 图片文档解析报 `Model(@None) not authorized`
- **修复**：`UPDATE tenant SET img2txt_id='qwen-vl-plus', rerank_id='gte-rerank'`
- **影响**：不修则 25 个 png/jpg/tif 文档解析失败

#### P14：流式聊天总时长保护
- **文件**：`/ragflow/api/db/services/dialog_service.py`
- **问题**：单个挂死的流式请求阻塞整个事件循环，导致所有后续请求排队
- **修复**：加 `CHAT_STREAM_MAX_SECONDS=180` 总时长保护
- **注意**：P14 的检查在循环体内，模型不吐第一个字时不生效（P16 修复此缺陷）

#### P15：锚定企业身份
- **位置**：MySQL `dialog.prompt_config`
- **问题**：助手不知道"企业"指谁，只给通用招标标准
- **修复**：重写 system prompt，锚定"【目标企业全称】"
- **影响**：不修则助手回答"企业未指明"，不做逐条比对

#### P16 + P16b：流式看门狗
- **文件**：`/ragflow/rag/llm/chat_model.py`
- **问题**：P14 的超时检查在循环体内，模型卡在推理阶段不吐字时永远不触发
- **修复**：P16 加独立看门狗线程（首 chunk 45s / 总时长 180s 超时断连）；P16b 修复 P16 引入的语法错误
- **影响**：不修则模型挂起时服务卡死

#### P17：流式中断详细错误日志
- **文件**：`/ragflow/rag/llm/chat_model.py`
- **问题**：`chat_streamly` 只捕获 `openai.APIError`，其他异常被静默吞掉
- **修复**：加 `except Exception` 全捕获 + 完整堆栈日志

#### P18：chunk 级追踪日志
- **文件**：`/ragflow/rag/llm/chat_model.py`
- **问题**：60s 断流真因不明
- **修复**：加 `[CHAT-TRACE] chunk#N` 日志，记录每个 chunk 的到达时间和数量

#### P19：检索 query 企业资质扩展（核心修复）
- **文件**：`/ragflow/api/db/services/dialog_service.py`
- **问题**：RAGFlow 检索 query = 用户原话。用户问"企业是否可以投标"，检索词就是这几个字，永远搜不到"营业执照/ISO9001/财务报表"——因为用户没在问题里提这些词。助手诚实回答"知识库中未找到"，但检索根本没去搜。
- **修复**：在检索前用 LLM 推断资质维度（证照/财务/业绩/人员/信用/体系认证），生成多组检索 query，分别检索后合并去重
- **影响**：不修则投标分析时 38 个关键资质文档 0 召回

#### P19b：修复 P19 合并丢失 doc_id
- **文件**：`/ragflow/api/db/services/dialog_service.py`
- **问题**：P19 的 `_merge_kbinfos_by_chunk_id` 合并时丢了 `doc_id` 字段，下游 `decorate_answer` 访问 `d["doc_id"]` 报 KeyError
- **修复**：合并函数保留 `doc_id` 字段
- **注意**：P19b 必须跟在 P19 后面

### 4.3 补丁依赖关系

```
P1 → 独立
P2a → P2b → P2c → P2d（顺序执行）
P3 → P11（P11 是 P3 的增强版，但两者都保留）
P4 → 独立（MySQL）
P5 → 独立（.env）
P6 → P7 → P8 → P10（P10 修复 P7 引入的 NameError）
P9 → P9b → P9c → P9d（顺序执行）
P12 → 独立（MySQL）
P13 → 独立（MySQL）
P14 → P16 → P16b（P16b 修复 P16 的语法错误）
P15 → 独立（MySQL）
P17 → P18（日志增强，顺序无强依赖）
P19 → P19b（P19b 修复 P19 的 bug）
```

---

## 五、一键补丁脚本使用方法

### 5.1 基本用法

```bash
cd <部署目录>
bash apply_all_patches.sh
```

### 5.2 脚本行为

1. **前置检查**：确认容器 `docker-ragflow-cpu-1` 运行中、补丁目录存在
2. **逐个应用 24 个代码补丁**：base64 编码传参避免引号转义问题
3. **幂等设计**：已打的补丁输出 `already-applied` 自动跳过
4. **MySQL 配置修正**（P4）：max_tokens 128000
5. **SECRET_KEY 固定**（P5）：写入 .env
6. **重启容器**：使代码补丁生效
7. **汇总报告**：已应用/已跳过/失败数量

### 5.3 输出示例

```
[PATCH] 检查容器状态...
[PATCH] 容器运行中，补丁目录就绪
[PATCH] P1 附件上传 request.files
  [OK]   P1 附件上传 request.files
[PATCH] P2a 思维导图 import truncate
  [SKIP] P2a 思维导图 import truncate (已存在)
...
============================================
补丁应用完成
  已应用: 0
  已跳过: 24
  失败:   0
============================================
所有补丁就绪，可以正常使用了
```

### 5.4 何时需要运行

| 场景 | 是否需要运行 |
|------|-------------|
| 首次部署 | ✅ 必须 |
| 容器重启（docker restart） | ❌ 不需要（补丁在容器文件系统里，重启保留） |
| 电脑重启 | ❌ 不需要（容器重启保留补丁） |
| 容器重建（compose down + up） | ✅ 必须（补丁丢失） |
| 升级 RAGFlow 版本 | ✅ 必须（新版本代码覆盖旧补丁） |

---

## 六、日常运维操作

### 6.0 日常开机启动（推荐方式）

**方式一：双击一键启动脚本（推荐）**

双击运行 `<部署目录>\start_all_services.cmd`，脚本会自动：
1. 检查并启动 Ollama（等待最多 30 秒）
2. 检查并启动 Docker Desktop（等待最多 120 秒）
3. 拉起 RAGFlow 容器栈（`docker compose start`）
4. 显示容器状态

> 提示：ES 初始化需 2-5 分钟，Web 可能短暂 502，稍后刷新即可。
> 可将此脚本的快捷方式放入启动文件夹（`Win+R` → `shell:startup`）实现开机自启。

**方式二：手动命令启动**

```bash
# 查看所有容器状态
docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# 启动所有服务
cd <部署目录>\ragflow-0.22.1\docker
docker compose -f docker-compose-base.yml --profile elasticsearch up -d
docker compose --profile cpu up -d ragflow-cpu

# 停止所有服务
docker compose --profile cpu stop ragflow-cpu
docker compose -f docker-compose-base.yml --profile elasticsearch stop

# 重启 RAGFlow 主服务
docker restart docker-ragflow-cpu-1

# 查看 RAGFlow 日志
docker logs -f --tail 100 docker-ragflow-cpu-1

# 查看特定补丁日志
docker logs docker-ragflow-cpu-1 2>&1 | grep "P19-QUAL-EXPAND"
docker logs docker-ragflow-cpu-1 2>&1 | grep "CHAT-TRACE"
```

### 6.2 文档管理

```bash
# 批量重置失败文档（配合 Web UI 重新解析）
cd <部署目录>
bash retry_failed_docs.sh          # 重置所有失败文档
bash retry_failed_docs.sh 企业     # 只重置企业知识库的失败文档

# 查看失败文档统计
docker exec docker-mysql-1 mysql -uroot -pinfini_rag_flow rag_flow -e "
SELECT kb.name, COUNT(*) as failed
FROM document d JOIN knowledgebase kb ON d.kb_id=kb.id
WHERE d.progress=-1
GROUP BY kb.name;"
```

### 6.3 数据库操作

```bash
# 进入 MySQL
docker exec -it docker-mysql-1 mysql -uroot -pinfini_rag_flow rag_flow

# 常用查询
# 查看知识库
SELECT id, name FROM knowledgebase;

# 查看文档状态
SELECT name, progress, chunk_num, progress_msg FROM document WHERE progress=-1 LIMIT 10;

# 查看对话配置
SELECT name, similarity_threshold, vector_similarity_weight, top_n FROM dialog;

# 查看模型配置
SELECT llm_factory, llm_name, model_type, max_tokens FROM tenant_llm;
```

### 6.4 Elasticsearch 操作

```bash
# 查看索引
docker exec docker-es01-1 curl -s -k -u elastic:infini_rag_flow "https://es01:1200/_cat/indices?v"

# 查看文档数量
docker exec docker-es01-1 curl -s -k -u elastic:infini_rag_flow "https://es01:1200/ragflow_*/_count"

# 搜索测试
docker exec docker-es01-1 curl -s -k -u elastic:infini_rag_flow \
  -H "Content-Type: application/json" \
  "https://es01:1200/ragflow_*/_search" \
  -d '{"query":{"match":{"title_tks":"ISO9001"}},"size":5}'
```

---

## 七、电脑重启 / 容器重启 / 容器重建处理

### 7.1 三种场景对比

| 场景 | 代码补丁 | 数据库配置 | SECRET_KEY | 需要操作 |
|------|----------|-----------|------------|----------|
| 电脑重启 | ✅ 保留 | ✅ 保留 | ✅ 保留 | 无（容器自动拉起） |
| 容器重启（docker restart） | ✅ 保留 | ✅ 保留 | ✅ 保留 | 无 |
| 容器重建（compose down + up） | ❌ 丢失 | ✅ 保留 | ✅ 保留 | 运行 `apply_all_patches.sh` |

### 7.2 电脑重启后的处理

**正常情况下无需任何操作**，因为：
1. Docker Desktop 已设开机自启
2. 所有容器重启策略为 `always`
3. 代码补丁在容器文件系统里，重启保留
4. 数据库配置在 volume 里，重启保留
5. SECRET_KEY 在 .env 文件里，重启保留

**验证命令**：
```bash
# 检查容器是否自动拉起
docker ps --format "{{.Names}}\t{{.Status}}" | grep docker-

# 检查服务健康
curl -s -o /dev/null -w "%{http_code}" http://localhost/
# 应返回 200
```

如果容器没有自动拉起：
```bash
cd <部署目录>\ragflow-0.22.1\docker
docker compose -f docker-compose-base.yml --profile elasticsearch up -d
docker compose --profile cpu up -d ragflow-cpu
```

### 7.3 容器重建后的处理

```bash
# 1. 重建容器
cd <部署目录>\ragflow-0.22.1\docker
docker compose --profile cpu down ragflow-cpu
docker compose --profile cpu up -d ragflow-cpu

# 2. 等待服务启动
sleep 30

# 3. 重新应用补丁（关键！）
cd <部署目录>
bash apply_all_patches.sh

# 4. 验证
curl -s -o /dev/null -w "%{http_code}" http://localhost/
```

### 7.4 重启策略配置说明

当前所有容器已配置 `restart: always`：

```bash
# 查看重启策略
docker inspect docker-ragflow-cpu-1 --format '{{.HostConfig.RestartPolicy.Name}}'
# 应输出: always

# 如需修改
docker update --restart=always docker-ragflow-cpu-1
docker update --restart=always docker-mysql-1
docker update --restart=always docker-es01-1
docker update --restart=always docker-minio-1
docker update --restart=always docker-redis-1
```

compose 文件中也已配置（防止重建时退回）：
- `docker-compose.yml:48` → `restart: always`
- `docker-compose-base.yml` es01/mysql/minio/redis → `restart: always`

---

## 八、故障排查手册

### 8.1 常见问题速查表

| 症状 | 可能原因 | 排查命令 | 解决方案 |
|------|----------|----------|----------|
| ES 容器反复重启/崩溃 | `vm.max_map_count` 不足 | `docker exec docker-es01-1 sysctl vm.max_map_count` | 配置 .wslconfig（步骤 1b），需 262144 |
| 拉取镜像超时失败 | 未配镜像加速器 | Docker 设置看 registry-mirrors | 配置 daemon.json（步骤 1a） |
| 首次启动 Web 502 | ES 初始化中（正常） | `docker ps` 看 es01 是否 healthy | 等 2-5 分钟后刷新 |
| 页面打不开 | 容器未启动 | `docker ps` | 启动容器或运行 start_all_services.cmd |
| 页面打不开 | 单个请求卡死拖垮服务 | `docker logs` 看时间线 | 重启容器（P16 看门狗已修复） |
| 上传附件报错 | embedding 超限 | 日志搜 `OLLAMA-EMBED` | P11 已修复 |
| 上传后输入框卡死 | 前端状态未释放 | 浏览器 F12 看请求 | P9 已修复 |
| 每次重启要重新登录 | SECRET_KEY 变化 | 日志搜 `auto-generated` | P5 已修复 |
| 检索不到文档 | 相似度阈值太高 | 查 dialog 配置 | P12 已修复 |
| 图片文档解析失败 | 视觉模型未配置 | 查 tenant.img2txt_id | P13 已修复 |
| 投标分析说"资料缺失" | 检索 query 太窄 | 查 reference 字段 | P19 已修复 |
| `'doc_id'` KeyError | P19 合并丢失字段 | 日志搜 `doc_id` | P19b 已修复 |
| 模型报 `not authorized` | 模型未绑定 | 查 tenant_llm | 步骤 7 配置模型 |
| 长文档分析中途截断 | max_tokens 配置过低 | 查 tenant_llm.max_tokens | P4 已修复（128000） |

### 8.2 检索问题深度排查

如果助手回答"知识库中未找到"，按以下步骤排查：

**第一步：确认数据存在**
```sql
-- 查看文档是否解析成功
SELECT name, progress, chunk_num FROM document WHERE name LIKE '%关键词%';
-- progress=1 表示解析成功，chunk_num>0 表示有内容
```

**第二步：确认 BM25 能召回**
```bash
# 在容器内测试 ES 检索
docker exec docker-ragflow-cpu-1 python3 -c "
import sys; sys.path.insert(0, '/ragflow')
from common import settings; settings.init_settings()
from rag.utils import es_conn
from rag.utils.doc_store_conn import OrderByExpr
conn = es_conn.ESConnection()
res = conn.search(['docnm_kwd'], [], {'kb_id': ['934c1788f51011f1acb4ae28903bc84c']}, 
    [type('Q',(),{'fields':['title_tks^10'],'match_expr':'iso9001'})()],
    OrderByExpr(), 0, 10, 'ragflow_e29f7774f46d11f1951fd6aa49ba24fd',
    ['934c1788f51011f1acb4ae28903bc84c'])
print(conn.get_total(res))
"
```

**第三步：查看实际检索召回了什么**
```sql
-- 查看最近对话的 reference 字段
SELECT LEFT(reference, 500) FROM conversation ORDER BY create_date DESC LIMIT 1;
```

**第四步：确认 P19 补丁生效**
```bash
docker exec docker-ragflow-cpu-1 grep -c "P19-QUAL-EXPAND" /ragflow/api/db/services/dialog_service.py
# 应返回 4
```

### 8.3 流式聊天卡死排查

```bash
# 1. 查看是否有卡死的请求
docker logs docker-ragflow-cpu-1 2>&1 | grep "completion" | tail -5

# 2. 查看看门狗日志
docker logs docker-ragflow-cpu-1 2>&1 | grep "CHAT-WATCHDOG" | tail -10

# 3. 查看 chunk 追踪日志
docker logs docker-ragflow-cpu-1 2>&1 | grep "CHAT-TRACE" | tail -20

# 4. 查看流式错误日志
docker logs docker-ragflow-cpu-1 2>&1 | grep "CHAT-STREAM-ERR" | tail -10
```

### 8.4 向量化失败排查

```bash
# 查看 embedding 错误日志
docker logs docker-ragflow-cpu-1 2>&1 | grep -i "embedding\|OLLAMA-EMBED" | tail -20

# 检查 Ollama 服务
curl http://localhost:11434/api/tags

# 检查 bge-m3 模型
docker exec docker-ragflow-cpu-1 curl -s http://host.docker.internal:11434/api/tags
```

---

## 九、备份与恢复

### 9.1 备份内容

| 数据类型 | 备份方式 | 频率建议 |
|----------|----------|----------|
| MySQL 数据库 | `mysqldump` | 每日 |
| Elasticsearch 索引 | snapshot 或重建 | 每周 |
| MinIO 文件 | 直接复制 volume | 每周 |
| .env 配置 | 直接复制文件 | 变更时 |
| 补丁脚本 | 已有版本管理 | 变更时 |

### 9.2 MySQL 备份

```bash
# 备份
docker exec docker-mysql-1 mysqldump -uroot -pinfini_rag_flow rag_flow > ragflow_backup_$(date +%Y%m%d).sql

# 恢复
docker exec -i docker-mysql-1 mysql -uroot -pinfini_rag_flow rag_flow < ragflow_backup_20261215.sql
```

### 9.3 完整恢复流程

```bash
# 1. 恢复 MySQL 数据
docker exec -i docker-mysql-1 mysql -uroot -pinfini_rag_flow rag_flow < backup.sql

# 2. 恢复 MinIO 文件（复制 volume 数据）
# MinIO 数据在 docker volume 中，找到对应 volume 路径复制

# 3. 重建 Elasticsearch 索引
# 在 Web UI 中重新解析所有文档（或等待自动重建）

# 4. 应用补丁
cd <部署目录>
bash apply_all_patches.sh

# 5. 验证
curl -s -o /dev/null -w "%{http_code}" http://localhost/
```

---

## 十、附录：关键配置速查

### 10.1 容器信息

| 容器 | 镜像 | 端口 | 重启策略 |
|------|------|------|----------|
| docker-ragflow-cpu-1 | ragflow:v0.22.1 | 80/443/9380-9382 | always |
| docker-mysql-1 | mysql:8.0.39 | 5455→3306 | always |
| docker-es01-1 | elasticsearch:8.11.3 | 1200→9200 | always |
| docker-minio-1 | pgsty/silo:latest | 9000/9001 | always |
| docker-redis-1 | valkey/valkey:8 | 6379 | always |

### 10.2 数据库连接

```bash
# MySQL
docker exec -it docker-mysql-1 mysql -uroot -pinfini_rag_flow rag_flow

# 宿主机连接（如果开了端口映射）
mysql -h 127.0.0.1 -P 5455 -uroot -pinfini_rag_flow rag_flow
```

### 10.3 模型配置

| 用途 | 模型 | 提供商 | 备注 |
|------|------|--------|------|
| 聊天主模型 | qwen4-35b-a3b___OpenAI-API | 阿里云百炼 | max_tokens=128000 |
| 向量化 | bge-m3 | Ollama（本地） | 1024 维，host.docker.internal:11434 |
| 视觉解析 | qwen-vl-plus | 阿里云百炼 | 解析 png/jpg/tif |
| 重排 | gte-rerank | 阿里云百炼 | 提升检索精度 |
| 备用向量化 | text-embedding-v2/v3/v4 | 阿里云百炼 | — |

### 10.4 知识库信息

> 下表 kb_id 与文档数为**示例环境**的值，你新部署后 kb_id 会不同、文档数取决于你上传的资料。查询自己的 kb_id：`docker exec -it docker-mysql-1 mysql -uroot -pinfini_rag_flow rag_flow -e "SELECT id,name FROM knowledgebase;"`

| 知识库 | kb_id（示例） | 文档数（示例） | 用途 |
|--------|-------|--------|------|
| 企业知识库 | 934c1788f51011f1acb4ae28903bc84c | 917 | 企业资质/证照/业绩/人员 |
| 敏感资料库 | 97f372ccf51011f1acb4ae28903bc84c | 121 | 财务数据/子公司信息 |

### 10.5 检索参数（dialog "测试"）

| 参数 | 值 | 说明 |
|------|-----|------|
| similarity_threshold | 0.05 | 相似度阈值（P12 调优） |
| vector_similarity_weight | 0.7 | 向量权重（P12 调优） |
| top_n | 16 | 返回条数（P12 调优） |
| top_k | 1024 | ES 候选池大小 |

### 10.6 补丁文件清单

```
patches/
├── p1_document_app.py              # 附件上传 request.files
├── p2a_mindmap_import.py           # 思维导图 import truncate
├── p2b_mindmap_call.py             # 思维导图单段截断
├── p2c_mindmap_listkv.py           # 思维导图 unhashable 容错
├── p2d_mindmap_process.py          # 思维导图超时+减半重试
├── p3_ollama_truncate.py           # OllamaEmbed 截断 2048
├── p6_upload_debug.py              # 上传调试日志
├── p7_upload_resilient.py          # 上传错误容错
├── p8_no_retry_server_error.py     # 禁止 SERVER_ERROR 重试
├── p9_frontend_upload_state.py     # 前端上传状态保护(src)
├── p9b_dist_patch.py               # 前端 dist 上传状态保护
├── p9c_share_dist.py               # 前端 share dist 保护
├── p9d_scan_dist.py                # 扫描确认无遗漏
├── p10_document_app_logging_import.py  # 补 import logging
├── p11_aggressive_truncate.py      # 截断 1024 + 减半重试
├── p12_retrieval_tuning.py         # 检索参数调优
├── p13_tenant_vision_model.py      # 补全视觉/rerank 模型
├── p14_stream_timeout_guard.py     # 流式总时长保护
├── p15_anchor_company_identity.py  # 锚定企业身份
├── p16_watchdog_stream.py          # 流式看门狗
├── p16b_fix_watchdog_syntax.py     # 修复看门狗语法
├── p17_stream_error_log.py         # 流式中断错误日志
├── p18_chunk_trace.py              # chunk 级追踪
├── p19_qualification_query_expand.py  # 检索 query 企业资质扩展
├── p19b_fix_doc_id.py              # 修复合并丢失 doc_id
├── verify_p16.py                   # P16 验证脚本
├── verify_p19.py                   # P19 验证脚本
└── verify_p19b.py                  # P19b 验证脚本
```

### 10.7 关键日志标记

| 标记 | 含义 | 查看命令 |
|------|------|----------|
| `[P19-QUAL-EXPAND]` | 企业资质检索扩展 | `grep "P19-QUAL-EXPAND"` |
| `[CHAT-WATCHDOG]` | 流式看门狗 | `grep "CHAT-WATCHDOG"` |
| `[CHAT-TRACE]` | chunk 级追踪 | `grep "CHAT-TRACE"` |
| `[CHAT-STREAM-ERR]` | 流式中断错误 | `grep "CHAT-STREAM-ERR"` |
| `[OLLAMA-EMBED]` | 向量化重试 | `grep "OLLAMA-EMBED"` |
| `[UPLOAD-DEBUG]` | 上传调试 | `grep "UPLOAD-DEBUG"` |
| `[MINDMAP-DEBUG]` | 思维导图调试 | `grep "MINDMAP-DEBUG"` |

### 10.8 Python 文件用途与必要性说明

> 本仓库共有 43 个 Python 文件，**并非每个都是部署必需**。下表按"小白部署时是否用得到"分类，避免你困惑哪些该跑、哪些可忽略。

#### A. 部署核心 · 必用（27 个）

| 文件 | 作用 | 何时用 |
|------|------|--------|
| `patches/p1` ~ `p19b`（24 个功能补丁） | 修复上传/向量化/检索/流式/企业身份等问题 | `apply_all_patches.sh` 自动逐个执行 |
| `patches/verify_p16.py` / `verify_p19.py` / `verify_p19b.py`（3 个） | 验证对应补丁是否生效 | 打完补丁后手动跑，可选但推荐 |

> 这 27 个是部署真正用到的。`apply_all_patches.sh` 只执行 24 个功能补丁；3 个 verify 需手动运行验证。

#### B. 可选辅助工具（4 个，普通用户可跳过）

| 文件 | 作用 | 用前必改 |
|------|------|----------|
| `batch_upload.py` | 批量上传文档到知识库 | `KEY`（RAGFlow API Key） |
| `create_sensitive_kb.py` | 创建敏感资料库+批量上传+注入元数据 | `KEY`、`CORPUS`/`MANIFEST`/`LIST_FILE` 路径 |
| `step5_ragflow_sync.py` | RAGFlow 文档同步 | `KEY`、资料目录路径 |
| `check_zip.py` | 校验 ragflow 源码包完整性 | 无需改（自动定位） |

> **普通用户走 Web UI 上传文档即可，不需要这 4 个脚本。** 仅当文档量大、要脚本化批量处理时才用。

#### C. 诊断脚本 · 部署用不到（11 个 `diag_*`）

| 文件 | 用途 |
|------|------|
| `diag_all_convs` / `diag_last_conv` / `diag_conv_size` | 查对话记录/消息 |
| `diag_bigprompt` / `diag_stream` | 复现流式挂死（**依赖本地 `/tmp/qk.txt` 存 API Key**） |
| `diag_bm25` / `diag_recall` / `diag_retrieval` | 诊断检索召回 |
| `diag_rerank` | 诊断重排模型 |
| `diag_vision` / `diag_vision2` | 验证视觉模型 |

> 这些是开发排查 bug 时的诊断工具，**部署流程不会用到**。保留是为了后续你自己排查问题时参考。其中 `diag_bigprompt`/`diag_stream` 需先把 API Key 写入 `/tmp/qk.txt` 才能跑。

#### D. 关于 p9 系列前端补丁的说明

`p9` / `p9b` / `p9c` / `p9d` 修改的是容器内前端文件（`/ragflow/web/src` 和 `/ragflow/web/dist`）。经实测，**RAGFlow v0.22.1 官方镜像自带前端 src 和 dist**，因此这 4 个补丁在官方镜像上可正常工作：
- `p9_frontend`：改 `web/src/components/message-input/index.tsx`（官方镜像有此文件）
- `p9b` / `p9d`：用 glob 扫描 `web/dist/p__chat*` 等（官方镜像自带这些文件）
- `p9c`：硬编码了 `p__chat__share__index.eba7e799.async.js`——该文件名是 v0.22.1 官方构建产物，**仅适用于 v0.22.1**；若你换其他 RAGFlow 版本，此哈希会变，p9c 会落空（但 p9b 的 glob 兜底仍能覆盖）

> 结论：p9 系列在 v0.22.1 上可用；**升级 RAGFlow 版本后需重新确认前端文件名**。

#### 一句话总结

- **必跑**：24 个功能补丁（`apply_all_patches.sh` 自动）+ 3 个 verify（手动）
- **可跳过**：4 个辅助工具 + 11 个诊断脚本（进阶时才用）
- **p9 前端补丁**：v0.22.1 官方镜像上可用，换版本需核对文件名

---

## 版本历史

| 日期 | 版本 | 变更内容 |
|------|------|----------|
| 2026-12-14 | v1.0 | 初始部署，P1-P11 补丁 |
| 2026-12-14 | v1.1 | P12-P18 补丁（检索调优/流式保护） |
| 2026-12-14 | v1.2 | P19/P19b 补丁（企业资质检索扩展） |
| 2026-12-15 | v1.3 | 重启策略加固（always），本手册 |
| 2026-12-15 | v1.4 | 自检补全：.wslconfig/max_map_count、镜像加速、一键部署/启动脚本、账号登录、API Key 说明、ES 502 提示、故障排查补 4 条 |
| 2026-12-17 | v1.5 | GitHub 开源版：新增第 0 章「从零部署指引」；脱敏（企业名/真实密钥/管理员账号/云端点改为占位符）；路径泛化为 `<部署目录>`；P15 企业身份改为环境变量可配置 |
| 2026-12-17 | v1.6 | 小白可用性加固：修复脚本硬编码路径（自动定位）、补 `.env.example`、P15 企业身份经 `docker exec -e` 传入容器、新增「部署前必读 8 坑」；新增 10.8「Python 文件用途与必要性说明」（43 个文件分类：必用/可选/诊断/p9 前端补丁适用性） |

---

*本手册基于实际部署环境编写，所有配置和补丁均经过验证。如有疑问请联系运维人员。*