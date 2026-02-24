# IntelliKnow KMS 项目结构

```
IntelliKnow-KMS/
├── README.md                   # 项目说明文档
├── PROJECT_STRUCTURE.md        # 本文件
├── Dockerfile                  # Docker 镜像构建文件
├── docker-compose.yml          # Docker Compose 配置
├── start.sh                    # 启动脚本
│
├── backend/                    # FastAPI 后端
│   ├── main.py                 # 应用入口
│   ├── requirements.txt        # Python 依赖
│   ├── .env.example            # 环境变量示例
│   │
│   ├── api/                    # API 路由层
│   │   └── routes.py           # 所有 API 端点定义
│   │
│   ├── core/                   # 核心模块
│   │   ├── config.py           # 配置管理
│   │   ├── document_processor.py   # 文档解析处理
│   │   ├── vector_store.py     # FAISS 向量数据库
│   │   └── orchestrator.py     # 意图分类编排器
│   │
│   ├── models/                 # 数据模型
│   │   ├── database.py         # SQLAlchemy ORM 模型
│   │   └── schemas.py          # Pydantic 数据验证
│   │
│   └── services/               # 外部服务集成
│       ├── telegram_service.py # Telegram Bot
│       └── teams_service.py    # Microsoft Teams Bot
│
├── frontend/                   # 前端管理后台
│   └── index.html              # React SPA (单页应用)
│
├── sample_documents/           # 示例文档
│   ├── employee_handbook.txt   # 员工手册（人力资源）
│   └── expense_policy.txt      # 报销政策（财务）
│
└── docs/                       # 文档目录（待补充）
```

## 模块说明

### Backend (后端)

#### API 层 (`api/`)
- `routes.py`: 定义所有 RESTful API 端点
  - 系统状态和健康检查
  - 文档管理（CRUD、上传、删除）
  - 意图空间管理
  - 查询处理
  - 前端集成配置
  - 分析和报表

#### Core 层 (`core/`)
- `config.py`: 应用配置管理
  - 环境变量读取
  - 默认配置值
  - 目录初始化

- `document_processor.py`: 文档处理引擎
  - 支持 PDF、DOCX、XLSX、TXT 等格式
  - 文本提取和分块
  - 文档摘要生成

- `vector_store.py`: 向量数据库
  - FAISS 索引管理
  - 文档向量化和存储
  - 语义相似度搜索
  - OpenAI Embedding 集成

- `orchestrator.py`: 查询编排器
  - 意图分类（AI + 关键词）
  - 响应生成
  - 查询路由

#### Models 层 (`models/`)
- `database.py`: SQLAlchemy 数据库模型
  - Document: 文档表
  - IntentSpace: 意图空间表
  - QueryLog: 查询日志表
  - FrontendIntegration: 前端集成表
  - AnalyticsDaily: 每日统计表

- `schemas.py`: Pydantic 数据模式
  - 请求/响应数据验证
  - API 文档生成

#### Services 层 (`services/`)
- `telegram_service.py`: Telegram Bot 服务
  - 消息接收和发送
  - 命令处理
  - Webhook 处理

- `teams_service.py`: Microsoft Teams Bot 服务
  - 活动处理
  - 消息响应
  - Bot Framework 集成

### Frontend (前端)

- `index.html`: 单页应用
  - React 18 + Tailwind CSS
  - 仪表板、文档管理、意图空间、集成配置、分析
  - 响应式设计

### Sample Documents (示例文档)

- `employee_handbook.txt`: 员工手册示例
  - 入职离职流程
  - 考勤休假政策
  - 薪酬福利
  - 绩效发展

- `expense_policy.txt`: 报销政策示例
  - 报销流程
  - 差旅费标准
  - 日常费用规定
  - 发票管理

## 数据流

```
用户查询 (Telegram/Teams/Web)
    ↓
前端集成服务 (接收消息)
    ↓
API 路由 (验证请求)
    ↓
编排器 (意图分类)
    ↓
向量数据库 (语义搜索)
    ↓
响应生成 (AI/模板)
    ↓
前端集成服务 (发送回复)
    ↓
用户收到响应
```

## 技术栈

### 后端
- **框架**: FastAPI
- **数据库**: SQLite (SQLAlchemy ORM)
- **向量数据库**: FAISS
- **AI**: OpenAI GPT-3.5 / Embedding
- **文档处理**: PyPDF, python-docx, openpyxl
- **Bot 集成**: python-telegram-bot, botbuilder-core

### 前端
- **框架**: React 18 (CDN)
- **样式**: Tailwind CSS (CDN)
- **图表**: Recharts (CDN)
- **图标**: Lucide React (CDN)

## 扩展点

1. **添加新的文档格式支持**
   - 在 `document_processor.py` 中添加处理方法
   - 更新 `SUPPORTED_FORMATS` 字典

2. **添加新的前端集成**
   - 在 `services/` 创建新的服务类
   - 在 `models/database.py` 添加配置
   - 在 `api/routes.py` 添加 webhook 端点

3. **自定义意图分类逻辑**
   - 修改 `orchestrator.py` 中的 `IntentClassifier`
   - 可以集成其他 AI 模型或规则引擎

4. **更换向量数据库**
   - 修改 `vector_store.py` 中的 `VectorStore` 类
   - 保持相同的接口即可无缝切换
