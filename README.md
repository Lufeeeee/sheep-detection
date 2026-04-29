# SheepExpr-AI（羊面部表情异常检测与智能问诊系统）

本项目是一个完整的多端系统，包含：

- `backend`：FastAPI 后端（鉴权、票据桥接、检测接口、问诊接口、会话管理）
- `frontend`：Vue 3 网页端（登录/注册、图像检测、RAG 问诊、小程序扫码桥接）
- `weapp`：微信小程序端（登录、拍照识别、问诊）

---

## 1. 系统整体架构

```text
┌──────────────────────┐
│      Web 前端         │  Vue3 + Vite + Tailwind
│  frontend (5173)      │
└─────────┬────────────┘
          │ /api 代理（vite proxy）
          ▼
┌──────────────────────┐
│      FastAPI 后端     │  backend/main.py (8000)
│  - /api/auth/*        │
│  - /api/detect        │
│  - /api/chat          │
└──────┬───────────┬────┘
       │           │
       │           ├────────────► RAG 检索链路（rag_chain.py）
       │                          - Chroma 向量库（backend/chroma_db）
       │                          - Embedding（bge-m3）
       │                          - DeepSeek API（可选）
       │
       └──────────► YOLOv11 分类推理（本地权重，可失败回退 mock）

┌──────────────────────┐
│     微信小程序端      │  weapp/
│  login/detect/chat   │
└─────────┬────────────┘
          │ HTTP 请求 backend API
          ▼
     FastAPI 同一后端
```

### 关键业务流

1. **网页登录/注册**：`/api/auth/register`、`/api/auth/login`
2. **图像检测**：网页或小程序上传图片到 `/api/detect`
3. **智能问诊**：调用 `/api/chat`，优先走 RAG，失败回退 Mock
4. **小程序桥接登录**：
   - 网页端请求 `/api/auth/weapp/bridge-ticket` 生成短期 ticket
   - 网页端请求 `/api/auth/weapp/code` 生成二维码
   - 小程序扫码进入后携带 ticket，再调用 `/api/auth/weapp/login`

---

## 2. 目录结构与文件作用（详细）

```text
sheep-detection/
├─ README.md
├─ backend/
├─ frontend/
└─ weapp/
```

---

### 2.1 `backend/`（后端）

```text
backend/
├─ main.py
├─ rag_chain.py
├─ ingest.py
├─ list_db.py
├─ fix_httpx.py
├─ requirements.txt
├─ users.json
├─ chat_history.json
├─ bridge_tickets.json
├─ 简明羊病诊断与防治原色图谱.docx
└─ chroma_db/
```

- `main.py`
  - FastAPI 应用入口
  - 数据模型定义（Pydantic）
  - 用户注册/登录
  - 会话列表、详情、重命名、删除
  - 小程序桥接票据创建/查询/核销
  - 微信小程序码生成（官方码失败时回退开发二维码）
  - 图像检测接口 `/api/detect`（YOLO 或 mock）
  - 问诊接口 `/api/chat`（RAG 或 mock）
  - 本地 JSON 数据文件读写（用户、历史、票据）

- `rag_chain.py`
  - RAG 核心逻辑
  - 加载 Chroma 向量库
  - 向量检索 Top-K 文档
  - 组装 Prompt 后调用 DeepSeek 生成回复

- `ingest.py`
  - 知识库构建脚本
  - 读取 `docx`，按疾病/章节切分文本
  - 进行 embedding 并写入 Chroma 持久化目录

- `list_db.py`
  - 检查向量库内容（记录数、标题、片段预览）

- `fix_httpx.py`
  - 一次性修复脚本（历史用途）

- `requirements.txt`
  - 后端基础依赖（FastAPI、Uvicorn、requests 等）

- `users.json`
  - 注册用户数据（本地简易存储）

- `chat_history.json`
  - 聊天会话与消息记录

- `bridge_tickets.json`
  - 小程序桥接 ticket 存储（过期、核销状态）

- `简明羊病诊断与防治原色图谱.docx`
  - RAG 的原始知识文档

- `chroma_db/`
  - Chroma 持久化向量库目录

---

### 2.2 `frontend/`（网页端）

```text
frontend/
├─ index.html
├─ package.json
├─ package-lock.json
├─ vite.config.js
├─ tailwind.config.js
├─ postcss.config.js
├─ public/
│  └─ tunnel-url.json
├─ scripts/
│  └─ dev-with-tunnel.js
└─ src/
   ├─ main.js
   ├─ App.vue
   ├─ style.css
   ├─ api/
   │  └─ index.js
   └─ components/
      ├─ DetectPanel.vue
      └─ ChatPanel.vue
```

- `index.html`
  - Web 入口模板，挂载 Vue 根节点

- `package.json`
  - 前端依赖与脚本：
    - `npm run dev`：启动 Vite + cloudflared 辅助脚本
    - `npm run dev:vite`：仅启动 Vite
    - `npm run build`：打包
    - `npm run preview`：预览构建产物

- `vite.config.js`
  - Vite 配置
  - 关键是 `server.proxy`：将 `/api` 代理到 `http://localhost:8000`

- `public/tunnel-url.json`
  - cloudflared 地址状态文件（由脚本写入）

- `scripts/dev-with-tunnel.js`
  - 并行启动 Vite 与 cloudflared
  - 把 trycloudflare 地址写入 `public/tunnel-url.json`

- `src/main.js`
  - Vue 启动文件，挂载 `App.vue`

- `src/App.vue`
  - 页面主容器
  - 登录/注册入口
  - 小程序二维码桥接区
  - 检测与问诊模块切换

- `src/style.css`
  - 全局样式（基础样式、动画、布局辅助）

- `src/api/index.js`
  - Axios 封装
  - 对后端接口统一请求与错误处理

- `src/components/DetectPanel.vue`
  - 图像检测组件
  - 支持上传识别与实时摄像头识别

- `src/components/ChatPanel.vue`
  - 问诊聊天组件
  - 会话列表、切换、重命名、删除、消息发送

---

### 2.3 `weapp/`（微信小程序端）

```text
weapp/
├─ app.js
├─ app.json
├─ app.wxss
├─ project.config.json
├─ project.private.config.json
├─ sitemap.json
├─ utils/
│  ├─ api.js
│  └─ scene.js
└─ pages/
   ├─ login/
   │  ├─ index.js / index.wxml / index.wxss / index.json
   ├─ detect/
   │  ├─ index.js / index.wxml / index.wxss / index.json
   └─ chat/
      ├─ index.js / index.wxml / index.wxss / index.json
```

- `app.js`
  - 全局状态（`apiBaseUrl`、`user`、`token`）
  - 小程序启动时恢复本地登录态

- `app.json`
  - 页面路由、导航栏、tabBar 配置

- `app.wxss`
  - 全局样式与通用动效（含骨架/过渡）

- `utils/api.js`
  - 小程序请求封装（`wx.request` / `wx.uploadFile`）
  - 小程序登录、检测、问诊 API 调用

- `utils/scene.js`
  - 解析扫码进入时 URL 参数中的 `ticket`

- `pages/login/*`
  - 小程序登录页面（微信登录并进入系统）

- `pages/detect/*`
  - 小程序图片检测页面（拍照/选图 + 识别）

- `pages/chat/*`
  - 小程序问诊聊天页面

---

## 3. 启动后端步骤（Step-by-step）

以下以 Windows + PowerShell 为例。

### 3.1 进入目录

```powershell
cd E:\system\sheep-detection\backend
```

### 3.2 激活 Python 环境（示例）

```powershell
conda activate torchx
```

> 若你使用 venv，请切换到你的 venv 环境即可。

### 3.3 安装依赖

```powershell
pip install -r requirements.txt
```

### 3.4（可选）RAG/向量库相关依赖

如果你需要启用真实 RAG（而不是 mock），通常还需要：

```powershell
pip install python-docx openai langchain langchain-community langchain-huggingface chromadb sentence-transformers
```

### 3.5 配置环境变量（建议）

```powershell
$env:WECHAT_APPID="wx01781600550a4f58"
$env:WECHAT_APP_SECRET="你的真实小程序密钥"
$env:WECHAT_CODE_ENV="trial"
$env:DEEPSEEK_API_KEY="你的 DeepSeek API Key"
```

### 3.6（可选）构建/重建向量库

```powershell
python ingest.py
python list_db.py
```

### 3.7 启动后端

```powershell
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

启动后可访问：

- `http://127.0.0.1:8000/docs`（Swagger）
- `http://127.0.0.1:8000/redoc`

---

## 4. 启动前端步骤（Step-by-step）

### 4.1 进入目录

```powershell
cd E:\system\sheep-detection\frontend
```

### 4.2 安装依赖

```powershell
npm install
```

### 4.3 启动前端（推荐）

```powershell
npm run dev
```

该命令会：

1. 启动 Vite 开发服务器（默认 `5173`）
2. 尝试启动 cloudflared 隧道并写入 `public/tunnel-url.json`

如果不需要 cloudflared，仅启动 Vite：

```powershell
npm run dev:vite
```

### 4.4 访问地址

- 本机：`http://127.0.0.1:5173` 或 `http://localhost:5173`
- 局域网：`http://你的局域网IP:5173`

> 前端 `/api` 由 Vite 代理到后端 `http://localhost:8000`，所以后端必须已启动。

---

## 5. 运行建议与排查

### 5.1 推荐联调顺序

1. 先启动后端（确认 `/docs` 可访问）
2. 再启动前端
3. 最后启动微信开发者工具导入 `weapp/` 做联调

### 5.2 常见问题

- **后端启动报 `os is not defined`**：检查 `main.py` 是否有 `import os`
- **小程序真机请求失败**：`apiBaseUrl` 不能是 `127.0.0.1`，需要 HTTPS 公网地址
- **RAG 不生效**：检查 `DEEPSEEK_API_KEY`、`chroma_db` 是否存在、embedding 模型路径是否正确
- **识别接口返回 mock**：通常是 YOLO 权重路径不可用或模型加载失败

---

## 6. 当前系统功能清单

- ✅ 用户注册/登录（网页）
- ✅ 聊天会话管理（新建/重命名/删除/加载）
- ✅ 图片检测（上传 + 实时摄像头）
- ✅ 问诊 RAG（失败自动回退 mock）
- ✅ 网页到小程序扫码桥接登录
- ✅ 小程序检测与问诊

---

如果你希望，我可以继续给你补一版：

- **“一键启动脚本”章节**（后端 + 前端 + 可选 tunnel）
- **“接口总览表”章节**（每个 API 的入参与返回示例）
- **“部署章节”**（Windows 服务器 / Linux / Docker）
