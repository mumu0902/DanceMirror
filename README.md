# 舞镜 DanceMirror

本地舞蹈动作分析智能体：Python（FastAPI）+ React / Three.js，本机调试优先。

## 功能（一期）

- 对话式智能体：分析舞蹈视频、登记形象照片、列出工作区文件
- 默认 **规则 Agent**（无需大模型即可联调）；可切换本地 Ollama / OpenAI 兼容接口
- MediaPipe 姿态估计（未安装时自动用合成摆动姿态，保证前端能调）
- Three.js 3D 骨骼小人回放动作

> Cesium.js 更适合地球/场景级可视化；舞蹈小人优先用 Three.js。后续若要做舞台空间场景可再加 Cesium。

## 目录

```
backend/     FastAPI 智能体 + 姿态分析
frontend/    React + Vite + Three.js
```

## 环境要求

- Python 3.10+（当前机器若未安装，先装 [python.org](https://www.python.org/downloads/)，勾选 Add to PATH）
- Node.js 18+（已检测到可用）

## 启动后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python run.py
```

打开 http://127.0.0.1:8000/health 应返回 `{"status":"ok",...}`

### 可选：启用本地 LLM（Ollama）

1. 安装并启动 Ollama，拉取模型，例如 `ollama pull qwen2.5:7b`
2. 编辑 `backend/.env`：

```env
LLM_ENABLED=true
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:7b
```

## 启动前端

```powershell
cd frontend
npm install
npm run dev
```

打开 http://127.0.0.1:5173

## 本地调试流程

1. 前端上传舞蹈视频 / 形象照片
2. 对智能体说：「分析视频」或「登记形象」
3. 右侧对话返回工具结果；左侧 Three.js 小人播放姿态
4. 也可点「直接分析视频」跳过对话

## API 速查

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/api/status` | Agent / LLM 状态 |
| POST | `/api/chat` | 智能体对话 |
| POST | `/api/upload` | 上传文件 |
| POST | `/api/analyze` | 直接分析视频 |
| GET | `/api/pose/{name}` | 读取姿态 JSON |

## 下一步

- 照片 → 更像本人的 3D Avatar（SMPL / 重建服务）
- 动作评分、与示范视频对比
- 导出 FBX / 动作 JSON
