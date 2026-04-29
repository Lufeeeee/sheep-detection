import asyncio
import random
import logging
import io
import sys
import json
import hashlib
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import os
import requests
from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent
USERS_FILE = BASE_DIR / "users.json"
HISTORY_FILE = BASE_DIR / "chat_history.json"
BRIDGE_TICKETS_FILE = BASE_DIR / "bridge_tickets.json"


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    username: Optional[str] = None


class DetectResponse(BaseModel):
    status: str
    prediction: str
    confidence: float
    detail: Optional[dict] = None


class ChatResponse(BaseModel):
    status: str
    reply: str
    sources: Optional[list] = None
    session_id: Optional[str] = None


class AuthRequest(BaseModel):
    username: str
    password: str


class SessionRenameRequest(BaseModel):
    username: str
    title: str


class BridgeTicketCreateRequest(BaseModel):
    username: str


class BridgeTicketExchangeRequest(BaseModel):
    ticket: str
    appid: str


class WeappCodeLoginRequest(BaseModel):
    appid: str
    code: str
    ticket: Optional[str] = None


class WeappCodeRequest(BaseModel):
    ticket: str
    env_version: str = "trial"


def _load_json(path: Path, default_value):
    if not path.exists():
        return default_value
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default_value


def _save_json(path: Path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _ensure_files():
    if not USERS_FILE.exists():
        _save_json(USERS_FILE, {"users": []})
    if not HISTORY_FILE.exists():
        _save_json(HISTORY_FILE, {"sessions": []})
    if not BRIDGE_TICKETS_FILE.exists():
        _save_json(BRIDGE_TICKETS_FILE, {"tickets": []})


_ensure_files()

YOLO_READY = False
yolo_model = None
YOLO_WEIGHT = r"E:\system\ultralytics-main\runs\classify\runs\sheep_face_cls\weights\best.pt"
YOLO_ROOT = r"E:\system\ultralytics-main"
CLASS_LABEL = {"aphtha": "口疮 (Aphtha)", "normal": "正常 (Normal)", "pain": "异常 (Pain)"}

try:
    if YOLO_ROOT not in sys.path:
        sys.path.insert(0, YOLO_ROOT)
    from ultralytics import YOLO as _YOLO

    yolo_model = _YOLO(YOLO_WEIGHT)
    YOLO_READY = True
except Exception as _e:
    logger.warning(f"YOLOv11 加载失败 ({_e})，/api/detect 将回退 Mock")

RAG_READY = False
try:
    from rag_chain import rag_answer, load_vectorstore

    load_vectorstore()
    RAG_READY = True
except Exception as e:
    logger.warning(f"RAG 初始化失败 ({e})，/api/chat 将回退 Mock")

app = FastAPI(
    title="羊面部表情异常检测系统 API",
    description="支持羊面部图像检测与羊病知识问答的后端服务",
    version="2.3.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DEV_WEAPP_APPID = os.getenv("WECHAT_APPID", "wx01781600550a4f58")
WECHAT_APP_SECRET = os.getenv("WECHAT_APP_SECRET", "")
WECHAT_CODE_ENV = os.getenv("WECHAT_CODE_ENV", "trial")
WECHAT_TOKEN_CACHE = {"access_token": "", "expires_at": datetime.min}

MOCK_PREDICTIONS = [
    {"prediction": "正常 (Normal)", "confidence": 0.92},
    {"prediction": "异常 (Pain)", "confidence": 0.88},
    {"prediction": "口疮 (Aphtha)", "confidence": 0.81},
]
MOCK_REPLIES = [
    "根据描述，建议先观察体温、采食量和反刍情况，并隔离疑似异常个体。",
    "可能存在应激或炎症反应，建议补液、补充电解质和维生素，并持续监测。",
    "请重点检查口腔、鼻镜与粪便情况，必要时尽快联系执业兽医现场诊断。",
    "若出现高热、明显腹泻或呼吸困难，建议在 12-24 小时内进行专业处置。",
]


def _create_session(username: str) -> dict:
    db = _load_json(HISTORY_FILE, {"sessions": []})
    session = {
        "id": secrets.token_hex(8),
        "username": username,
        "title": "新会话",
        "updated_at": datetime.now().isoformat(),
        "messages": [
            {
                "role": "assistant",
                "content": "您好！我是羊病专家助手。请描述您观察到的羊只症状，我将为您提供专业建议。",
                "time": datetime.now().strftime("%H:%M"),
            }
        ],
    }
    db["sessions"].append(session)
    _save_json(HISTORY_FILE, db)
    return session


def _append_message(session_id: str, role: str, content: str):
    db = _load_json(HISTORY_FILE, {"sessions": []})
    for s in db["sessions"]:
        if s["id"] == session_id:
            s["messages"].append({"role": role, "content": content, "time": datetime.now().strftime("%H:%M")})
            if role == "user" and s.get("title", "新会话") == "新会话":
                s["title"] = content[:18] + ("..." if len(content) > 18 else "")
            s["updated_at"] = datetime.now().isoformat()
            _save_json(HISTORY_FILE, db)
            return


def _rename_session(session_id: str, username: str, title: str):
    db = _load_json(HISTORY_FILE, {"sessions": []})
    for s in db["sessions"]:
        if s["id"] == session_id and s.get("username") == username:
            s["title"] = (title or "").strip()[:40] or "未命名会话"
            s["updated_at"] = datetime.now().isoformat()
            _save_json(HISTORY_FILE, db)
            return s
    return None


def _delete_session(session_id: str, username: str) -> bool:
    db = _load_json(HISTORY_FILE, {"sessions": []})
    before = len(db["sessions"])
    db["sessions"] = [s for s in db["sessions"] if not (s["id"] == session_id and s.get("username") == username)]
    if len(db["sessions"]) != before:
        _save_json(HISTORY_FILE, db)
        return True
    return False


def _purge_expired_tickets(db: dict):
    now = datetime.now()
    db["tickets"] = [
        t
        for t in db.get("tickets", [])
        if datetime.fromisoformat(t.get("expires_at", now.isoformat())) > now and not t.get("used", False)
    ]


def _create_bridge_ticket(username: str, appid: str, ttl_seconds: int = 300):
    db = _load_json(BRIDGE_TICKETS_FILE, {"tickets": []})
    _purge_expired_tickets(db)

    # 微信小程序码 scene 最长 32 个可见字符，当前采用 ticket=<token>
    # 因此 token 长度控制在 16，确保 scene 总长度为 23（ticket= + 16）
    ticket = secrets.token_hex(8)
    now = datetime.now()
    expires_at = now + timedelta(seconds=ttl_seconds)
    payload = {
        "ticket": ticket,
        "username": username,
        "appid": appid,
        "created_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
        "used": False,
        "used_at": None,
    }
    db["tickets"].append(payload)
    _save_json(BRIDGE_TICKETS_FILE, db)
    return payload


def _get_ticket(ticket: str):
    db = _load_json(BRIDGE_TICKETS_FILE, {"tickets": []})
    _purge_expired_tickets(db)
    target = next((t for t in db.get("tickets", []) if t.get("ticket") == ticket), None)
    _save_json(BRIDGE_TICKETS_FILE, db)
    return target


def _consume_ticket(ticket: str, appid: str):
    db = _load_json(BRIDGE_TICKETS_FILE, {"tickets": []})
    _purge_expired_tickets(db)

    for t in db.get("tickets", []):
        if t.get("ticket") != ticket:
            continue
        if t.get("used"):
            return None, "ticket 已被使用"
        if t.get("appid") != appid:
            return None, "appid 不匹配"
        if datetime.fromisoformat(t.get("expires_at")) <= datetime.now():
            return None, "ticket 已过期"

        t["used"] = True
        t["used_at"] = datetime.now().isoformat()
        _save_json(BRIDGE_TICKETS_FILE, db)
        return t, None

    _save_json(BRIDGE_TICKETS_FILE, db)
    return None, "ticket 不存在"


def _get_wechat_access_token():
    now = datetime.now()
    if WECHAT_TOKEN_CACHE.get("access_token") and WECHAT_TOKEN_CACHE.get("expires_at", datetime.min) > now:
        return WECHAT_TOKEN_CACHE["access_token"], None

    if not WECHAT_APP_SECRET:
        return None, "未配置 WECHAT_APP_SECRET，使用开发模式二维码"

    url = "https://api.weixin.qq.com/cgi-bin/token"
    params = {
        "grant_type": "client_credential",
        "appid": DEV_WEAPP_APPID,
        "secret": WECHAT_APP_SECRET,
    }
    try:
        resp = requests.get(url, params=params, timeout=8)
        data = resp.json()
        token = data.get("access_token")
        if not token:
            return None, data.get("errmsg", "获取 access_token 失败")
        expires_in = int(data.get("expires_in", 7200))
        WECHAT_TOKEN_CACHE["access_token"] = token
        WECHAT_TOKEN_CACHE["expires_at"] = now + timedelta(seconds=max(60, expires_in - 120))
        return token, None
    except Exception as e:
        return None, f"请求微信 token 异常: {e}"


@app.get("/")
async def root():
    return {
        "message": "羊面部表情异常检测系统 API 已启动",
        "version": "2.3.0",
        "yolo_ready": YOLO_READY,
        "rag_ready": RAG_READY,
        "weapp_dev": {"appid": DEV_WEAPP_APPID, "bridge_enabled": True},
    }


@app.post("/api/auth/register")
async def register(req: AuthRequest):
    username = req.username.strip()
    password = req.password.strip()
    if len(username) < 3:
        raise HTTPException(status_code=400, detail="用户名至少 3 位")
    if len(password) < 6:
        raise HTTPException(status_code=400, detail="密码至少 6 位")

    users_db = _load_json(USERS_FILE, {"users": []})
    if any(u["username"] == username for u in users_db["users"]):
        raise HTTPException(status_code=400, detail="用户名已存在")

    users_db["users"].append({"username": username, "password_hash": _hash_password(password), "created_at": datetime.now().isoformat()})
    _save_json(USERS_FILE, users_db)
    _create_session(username)
    return {"status": "success", "user": {"username": username}}


@app.post("/api/auth/login")
async def login(req: AuthRequest):
    username = req.username.strip()
    password = req.password.strip()
    users_db = _load_json(USERS_FILE, {"users": []})
    user = next((u for u in users_db["users"] if u["username"] == username), None)
    if not user or user.get("password_hash") != _hash_password(password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return {"status": "success", "user": {"username": username}}


@app.get("/api/chat/sessions")
async def list_chat_sessions(username: str = Query(...)):
    db = _load_json(HISTORY_FILE, {"sessions": []})
    sessions = [{"id": s["id"], "title": s.get("title", "新会话"), "updated_at": s.get("updated_at")} for s in db["sessions"] if s.get("username") == username]
    sessions.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
    return {"status": "success", "sessions": sessions}


@app.get("/api/chat/sessions/{session_id}")
async def get_chat_session(session_id: str, username: str = Query(...)):
    db = _load_json(HISTORY_FILE, {"sessions": []})
    session = next((s for s in db["sessions"] if s["id"] == session_id and s.get("username") == username), None)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"status": "success", "session": session}


@app.post("/api/chat/sessions")
async def create_chat_session(username: str = Query(...)):
    session = _create_session(username)
    return {"status": "success", "session": {"id": session["id"], "title": session["title"], "updated_at": session["updated_at"], "messages": session["messages"]}}


@app.patch("/api/chat/sessions/{session_id}")
async def rename_chat_session(session_id: str, req: SessionRenameRequest):
    session = _rename_session(session_id, req.username, req.title)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"status": "success", "session": {"id": session["id"], "title": session["title"], "updated_at": session["updated_at"]}}


@app.delete("/api/chat/sessions/{session_id}")
async def delete_chat_session(session_id: str, username: str = Query(...)):
    ok = _delete_session(session_id, username)
    if not ok:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"status": "success"}


@app.post("/api/auth/weapp/bridge-ticket")
async def create_weapp_bridge_ticket(req: BridgeTicketCreateRequest):
    username = req.username.strip()
    users_db = _load_json(USERS_FILE, {"users": []})
    if not any(u["username"] == username for u in users_db["users"]):
        raise HTTPException(status_code=404, detail="用户不存在")

    payload = _create_bridge_ticket(username=username, appid=DEV_WEAPP_APPID, ttl_seconds=300)
    return {
        "status": "success",
        "ticket": payload["ticket"],
        "appid": DEV_WEAPP_APPID,
        "expires_at": payload["expires_at"],
    }


@app.get("/api/auth/weapp/bridge-ticket/{ticket}")
async def get_weapp_bridge_ticket(ticket: str):
    t = _get_ticket(ticket)
    if not t:
        raise HTTPException(status_code=404, detail="ticket 不存在或已过期")
    return {
        "status": "success",
        "ticket": {
            "ticket": t["ticket"],
            "username": t["username"],
            "appid": t["appid"],
            "expires_at": t["expires_at"],
            "used": t["used"],
        },
    }


@app.post("/api/auth/weapp/code")
async def get_weapp_code(req: WeappCodeRequest):
    ticket = req.ticket.strip()
    t = _get_ticket(ticket)
    if not t:
        raise HTTPException(status_code=404, detail="ticket 不存在或已过期")

    env_version = (req.env_version or WECHAT_CODE_ENV).strip().lower()
    if env_version not in {"develop", "trial", "release"}:
        raise HTTPException(status_code=400, detail="env_version 仅支持 develop/trial/release")

    scene = f"ticket={ticket}"
    page = "pages/login/index"

    token, err = _get_wechat_access_token()
    if err or not token:
        dev_url = f"weixin://dl/business/?t=SheepExprAI&appid={DEV_WEAPP_APPID}&path={page}&scene={scene}"
        qr_api = f"https://api.qrserver.com/v1/create-qr-code/?size=360x360&margin=10&data={dev_url}"
        return {
            "status": "success",
            "mode": "dev_qr_fallback",
            "appid": DEV_WEAPP_APPID,
            "ticket": ticket,
            "scene": scene,
            "page": page,
            "env_version": env_version,
            "weapp_code_url": qr_api,
            "reason": err,
        }

    wx_url = f"https://api.weixin.qq.com/wxa/getwxacodeunlimit?access_token={token}"
    payload = {
        "scene": scene,
        "page": page,
        "check_path": False,
        "env_version": env_version,
        "width": 360,
    }
    try:
        resp = requests.post(wx_url, json=payload, timeout=12)
        if resp.headers.get("Content-Type", "").startswith("image/"):
            import base64

            b64 = base64.b64encode(resp.content).decode("utf-8")
            return {
                "status": "success",
                "mode": "official_weapp_code",
                "appid": DEV_WEAPP_APPID,
                "ticket": ticket,
                "scene": scene,
                "page": page,
                "env_version": env_version,
                "image_data_url": f"data:image/png;base64,{b64}",
            }

        data = resp.json()
        dev_url = f"weixin://dl/business/?t=SheepExprAI&appid={DEV_WEAPP_APPID}&path={page}&scene={scene}"
        qr_api = f"https://api.qrserver.com/v1/create-qr-code/?size=360x360&margin=10&data={dev_url}"
        return {
            "status": "success",
            "mode": "dev_qr_fallback",
            "appid": DEV_WEAPP_APPID,
            "ticket": ticket,
            "scene": scene,
            "page": page,
            "env_version": env_version,
            "weapp_code_url": qr_api,
            "reason": data.get("errmsg", "微信码生成失败"),
        }
    except Exception as e:
        dev_url = f"weixin://dl/business/?t=SheepExprAI&appid={DEV_WEAPP_APPID}&path={page}&scene={scene}"
        qr_api = f"https://api.qrserver.com/v1/create-qr-code/?size=360x360&margin=10&data={dev_url}"
        return {
            "status": "success",
            "mode": "dev_qr_fallback",
            "appid": DEV_WEAPP_APPID,
            "ticket": ticket,
            "scene": scene,
            "page": page,
            "env_version": env_version,
            "weapp_code_url": qr_api,
            "reason": str(e),
        }


@app.post("/api/auth/weapp/exchange")
async def exchange_weapp_ticket(req: BridgeTicketExchangeRequest):
    if req.appid.strip() != DEV_WEAPP_APPID:
        raise HTTPException(status_code=400, detail="appid 非法")

    t, err = _consume_ticket(ticket=req.ticket.strip(), appid=req.appid.strip())
    if err:
        raise HTTPException(status_code=400, detail=err)

    return {
        "status": "success",
        "user": {"username": t["username"]},
        "login_type": "weapp_bridge",
        "session_token": secrets.token_urlsafe(24),
    }


@app.post("/api/auth/weapp/login")
async def weapp_login_dev(req: WeappCodeLoginRequest):
    if req.appid.strip() != DEV_WEAPP_APPID:
        raise HTTPException(status_code=400, detail="appid 非法")

    if req.ticket:
        t, err = _consume_ticket(ticket=req.ticket.strip(), appid=req.appid.strip())
        if err:
            raise HTTPException(status_code=400, detail=err)
        username = t["username"]
    else:
        users_db = _load_json(USERS_FILE, {"users": []})
        if len(users_db["users"]) == 0:
            raise HTTPException(status_code=400, detail="暂无可用用户，请先注册网页账号")
        username = users_db["users"][0]["username"]

    return {
        "status": "success",
        "mode": "dev_link",
        "user": {"username": username},
        "openid": f"dev_openid_{req.code.strip()[:10]}",
        "session_token": secrets.token_urlsafe(24),
    }


@app.post("/api/detect", response_model=DetectResponse)
async def detect_sheep_expression(file: UploadFile = File(...)):
    allowed_types = ["image/jpeg", "image/png", "image/jpg", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {file.content_type}，请上传 JPG/PNG/WebP 图片")

    if YOLO_READY:
        try:
            image_bytes = await file.read()

            def _infer():
                from PIL import Image

                img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
                results = yolo_model.predict(img, verbose=False, imgsz=224)
                probs = results[0].probs
                top1_idx = int(probs.top1)
                top1_conf = float(probs.top1conf)
                class_name = yolo_model.names[top1_idx]
                label = CLASS_LABEL.get(class_name, class_name)
                all_probs = {CLASS_LABEL.get(yolo_model.names[i], yolo_model.names[i]): round(float(probs.data[i]), 4) for i in range(len(yolo_model.names))}
                return label, top1_conf, all_probs

            label, confidence, all_probs = await asyncio.get_running_loop().run_in_executor(None, _infer)
            return DetectResponse(status="success", prediction=label, confidence=round(confidence, 4), detail={"filename": file.filename, "mode": "yolov11", "all_probs": all_probs})
        except Exception as e:
            logger.error(f"YOLOv11 推理失败，回退 Mock: {e}")

    await asyncio.sleep(1.0)
    mock = random.choice(MOCK_PREDICTIONS)
    return DetectResponse(status="success", prediction=mock["prediction"], confidence=round(random.uniform(0.75, 0.99), 4), detail={"filename": file.filename, "mode": "mock"})


@app.post("/api/chat", response_model=ChatResponse)
async def expert_chat(request: ChatRequest):
    session_id = request.session_id
    if request.username and not session_id:
        session_id = _create_session(request.username)["id"]

    if request.username and session_id:
        _append_message(session_id, "user", request.message)

    if RAG_READY:
        try:
            result = await rag_answer(request.message)
            reply_text = result["reply"]
            if request.username and session_id:
                _append_message(session_id, "assistant", reply_text)
            return ChatResponse(status="success", reply=reply_text, sources=result.get("sources"), session_id=session_id)
        except Exception as e:
            logger.error(f"RAG 回答失败，回退 Mock: {e}")

    await asyncio.sleep(1.0)
    reply_text = random.choice(MOCK_REPLIES)
    if request.username and session_id:
        _append_message(session_id, "assistant", reply_text)
    return ChatResponse(status="success", reply=reply_text, sources=None, session_id=session_id)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
