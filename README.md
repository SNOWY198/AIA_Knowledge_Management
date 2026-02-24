# IntelliKnow KMS - 智能知识管理系统

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9+-blue.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/FastAPI-0.109+-green.svg" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-18+-blue.svg" alt="React 18">
  <img src="https://img.shields.io/badge/FAISS-Vector%20DB-orange.svg" alt="FAISS">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="MIT License">
</p>

IntelliKnow KMS 是一个由生成式 AI 驱动的企业知识管理系统，旨在解决企业信息碎片化、知识检索效率低下和沟通渠道孤立的问题。

## ✨ 核心功能

### 1. 多前端集成
- **Telegram Bot**: 用户可通过 Telegram 直接查询企业知识
- **Microsoft Teams Bot**: 集成 Teams 工作流，支持团队协作场景
- **Web 管理后台**: 直观的管理界面，支持所有管理操作

### 2. 文档驱动的知识库
- 支持 **PDF、DOCX/DOC、XLSX/XLS、TXT、Markdown** 等多种格式
- AI 驱动的内容解析和结构化
- 自动分块和向量化存储
- 语义搜索，快速定位相关信息

### 3. 智能意图分类（编排器）
- AI 驱动的查询意图分类
- 可配置的置信度阈值（默认 70%）
- 支持关键词辅助分类
- 自动回退到"通用"意图空间
- 预定义意图空间：人力资源、法务、财务

### 4. 分析与监控
- 实时查询统计和趋势分析
- 意图分布和来源分析
- 分类准确率监控
- 知识库使用分析

## 🚀 快速开始

### 环境要求
- Python 3.9+
- Node.js 18+ (可选，用于前端开发)
- OpenAI API Key (可选，用于 AI 功能)

### 安装步骤

1. **克隆仓库**
```bash
git clone https://github.com/yourusername/intelliknow-kms.git
cd intelliknow-kms
```

2. **创建虚拟环境**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

3. **安装依赖**
```bash
cd backend
pip install -r requirements.txt
```

4. **配置环境变量**
```bash
cp .env.example .env
# 编辑 .env 文件，配置以下变量：
# - OPENAI_API_KEY (可选)
# - TELEGRAM_BOT_TOKEN (可选)
# - TEAMS_APP_ID 和 TEAMS_APP_PASSWORD (可选)
```

5. **启动服务**
```bash
python main.py
```

服务将在 `http://localhost:8000` 启动。

6. **访问管理后台**
打开浏览器访问 `http://localhost:8000`，即可看到管理后台界面。

## 📁 项目结构

```
IntelliKnow-KMS/
├── backend/                    # FastAPI 后端
│   ├── api/                   # API 路由
│   │   └── routes.py          # 主要 API 端点
│   ├── core/                  # 核心模块
│   │   ├── config.py          # 配置管理
│   │   ├── document_processor.py  # 文档处理
│   │   ├── vector_store.py    # FAISS 向量数据库
│   │   └── orchestrator.py    # 意图分类编排器
│   ├── models/                # 数据模型
│   │   ├── database.py        # SQLAlchemy 模型
│   │   └── schemas.py         # Pydantic 模式
│   ├── services/              # 外部服务集成
│   │   ├── telegram_service.py    # Telegram Bot
│   │   └── teams_service.py   # Microsoft Teams Bot
│   ├── main.py                # 应用入口
│   └── requirements.txt       # Python 依赖
├── frontend/                   # React 前端
│   ├── index.html             # 管理后台 SPA
│   └── ...
├── sample_documents/           # 示例文档
├── docs/                       # 文档
└── README.md                   # 本文件
```

## 🔌 API 端点

### 系统状态
- `GET /api/v1/health` - 健康检查
- `GET /api/v1/status` - 系统状态

### 文档管理
- `GET /api/v1/documents` - 列出文档
- `POST /api/v1/documents/upload` - 上传文档
- `GET /api/v1/documents/{id}` - 获取文档详情
- `DELETE /api/v1/documents/{id}` - 删除文档
- `POST /api/v1/documents/{id}/reprocess` - 重新处理文档

### 意图空间
- `GET /api/v1/intent-spaces` - 列出意图空间
- `POST /api/v1/intent-spaces` - 创建意图空间
- `GET /api/v1/intent-spaces/{id}` - 获取意图空间详情
- `PUT /api/v1/intent-spaces/{id}` - 更新意图空间
- `DELETE /api/v1/intent-spaces/{id}` - 删除意图空间

### 查询处理
- `POST /api/v1/query` - 提交查询
- `GET /api/v1/query-logs` - 获取查询日志

### 前端集成
- `GET /api/v1/integrations` - 列出集成
- `PUT /api/v1/integrations/{id}` - 更新集成配置
- `POST /api/v1/integrations/{id}/test` - 测试集成

### 分析
- `GET /api/v1/analytics/dashboard` - 仪表板数据
- `GET /api/v1/analytics/time-series` - 时间序列数据

### Webhook
- `POST /api/v1/webhook/telegram` - Telegram Webhook
- `POST /api/v1/webhook/teams` - Teams Webhook

## 🤖 前端集成配置

### Telegram Bot

1. 在 Telegram 中搜索 `@BotFather`
2. 发送 `/newbot` 创建新 Bot
3. 获取 Bot Token
4. 在管理后台的"前端集成"页面配置 Token
5. 设置 Webhook URL（如果使用 Webhook 模式）

### Microsoft Teams Bot

1. 在 [Azure Portal](https://portal.azure.com) 注册 Bot
2. 获取 App ID 和 App Password
3. 在管理后台配置凭证
4. 配置 Teams 应用的 manifest.json

## 🧠 AI 功能说明

### 意图分类
系统使用 AI 对查询进行意图分类，支持以下方式：

1. **AI 分类**: 使用 OpenAI GPT 模型分析查询语义
2. **关键词匹配**: 基于意图空间配置的关键词快速匹配
3. **回退机制**: 当置信度低于阈值时，回退到"通用"意图空间

### 响应生成
- 基于检索到的文档内容生成回答
- 自动引用来源文档
- 支持"无匹配"友好提示

## 📊 默认意图空间

| 意图空间 | 描述 | 关键词示例 |
|---------|------|-----------|
| 人力资源 | 人事政策、员工福利、招聘流程 | 员工、招聘、培训、薪资、福利、假期 |
| 法务 | 合同管理、合规要求、法律事务 | 合同、法律、合规、知识产权、隐私 |
| 财务 | 报销流程、预算管理、财务政策 | 报销、预算、发票、采购、付款 |

## 🔧 配置选项

### 环境变量

| 变量名 | 说明 | 默认值 |
|-------|------|-------|
| `OPENAI_API_KEY` | OpenAI API 密钥 | None |
| `OPENAI_MODEL` | 使用的 GPT 模型 | gpt-3.5-turbo |
| `TELEGRAM_BOT_TOKEN` | Telegram Bot Token | None |
| `TEAMS_APP_ID` | Teams Bot App ID | None |
| `TEAMS_APP_PASSWORD` | Teams Bot App Password | None |
| `INTENT_CONFIDENCE_THRESHOLD` | 意图分类置信度阈值 | 0.7 |
| `CHUNK_SIZE` | 文档分块大小 | 1000 |
| `TOP_K_RESULTS` | 检索结果数量 | 5 |

## 📝 使用示例

### 上传文档
```bash
curl -X POST "http://localhost:8000/api/v1/documents/upload" \
  -F "file=@employee_handbook.pdf" \
  -F "intent_space_id=hr_space_id"
```

### 提交查询
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "公司的年假政策是什么？",
    "source": "api",
    "user_id": "user123"
  }'
```

### 创建意图空间
```bash
curl -X POST "http://localhost:8000/api/v1/intent-spaces" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "IT支持",
    "description": "IT技术支持和系统使用相关问题",
    "keywords": ["电脑", "网络", "密码", "系统", "软件"]
  }'
```

## 🧪 测试

运行测试：
```bash
cd backend
pytest
```

## 🚢 部署

### 使用 Docker

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/ .
COPY frontend/ ./static/

EXPOSE 8000

CMD ["python", "main.py"]
```

### 使用 Gunicorn

```bash
gunicorn -w 4 -k uvicorn.workers.UvicornWorker main:app
```

## 📈 未来规划

- [ ] 支持更多文档格式（PPT、图片 OCR）
- [ ] 多语言支持
- [ ] 用户权限管理
- [ ] 对话历史管理
- [ ] 更高级的 RAG 功能
- [ ] 支持更多前端集成（Slack、Discord、企业微信）

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

MIT License - 详见 [LICENSE](LICENSE) 文件

## 🙏 致谢

- [FastAPI](https://fastapi.tiangolo.com/)
- [FAISS](https://github.com/facebookresearch/faiss)
- [LangChain](https://langchain.com/)
- [OpenAI](https://openai.com/)

---

<p align="center">
  Made with ❤️ by IntelliKnow Team
</p>
