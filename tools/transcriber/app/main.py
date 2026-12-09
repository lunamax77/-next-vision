"""社内AI文字起こし — Webサーバー"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import shutil
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, db, diarize, exporters, jobs, live
from .config import ROOT, settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("transcriber")

STATIC = ROOT / "static"
COOKIE = "nvt_session"
ALLOWED_EXT = {
    ".mp3", ".m4a", ".wav", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".webm",
    ".mp4", ".mov", ".mkv", ".avi", ".wmv", ".3gp", ".amr", ".caf",
}

@asynccontextmanager
async def _lifespan(_app: FastAPI):
    _startup()
    yield


def _startup() -> None:
    db.init(settings.db_path)
    jobs.start_worker()
    log.info("起動: http://%s:%s  エンジン=%s  AI=%s  話者分離=%s", settings.host, settings.port,
             settings.engine, "有効" if settings.ai_enabled else "未設定",
             "有効" if diarize.available() else "無効")


app = FastAPI(title="社内AI文字起こし", docs_url=None, redoc_url=None, lifespan=_lifespan)


# ---------------- 認証(APP_PASSWORD を設定したときだけ) ----------------

def _token() -> str:
    secret = db.get_setting("session_secret")
    if not secret:
        secret = secrets.token_hex(32)
        db.set_setting("session_secret", secret)
    return hmac.new(secret.encode(), settings.app_password.encode(), hashlib.sha256).hexdigest()


def _authed(cookies: dict[str, str]) -> bool:
    if not settings.app_password:
        return True
    return hmac.compare_digest(cookies.get(COOKIE, ""), _token())


@app.middleware("http")
async def _auth(request: Request, call_next):
    path = request.url.path
    if (path.startswith("/api/") or path.startswith("/media/")) and path not in ("/api/login", "/api/me"):
        if not _authed(request.cookies):
            return JSONResponse({"detail": "ログインしてください"}, status_code=401)
    return await call_next(request)


class LoginIn(BaseModel):
    password: str


@app.post("/api/login")
def login(body: LoginIn) -> Response:
    if not settings.app_password or not hmac.compare_digest(body.password.encode(), settings.app_password.encode()):
        raise HTTPException(401, "パスワードが違います")
    resp = JSONResponse({"ok": True})
    resp.set_cookie(COOKIE, _token(), httponly=True, samesite="lax", max_age=60 * 60 * 24 * 30)
    return resp


@app.post("/api/logout")
def logout() -> Response:
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE)
    return resp


@app.get("/api/me")
def me(request: Request) -> dict[str, Any]:
    return {"auth_required": bool(settings.app_password), "authed": _authed(request.cookies)}


# ---------------- 設定 ----------------

@app.get("/api/config")
def config() -> dict[str, Any]:
    return {
        "engine": settings.engine,
        "engine_sends_audio_outside": settings.engine_sends_audio_outside,
        "model": {"local": settings.whisper_model, "openai": settings.openai_stt_model}.get(settings.engine, settings.engine),
        "diarization": diarize.available(),
        "ai_enabled": settings.ai_enabled,
        "ai_model": settings.claude_model,
        "templates": [{"id": k, "label": v["label"]} for k, v in ai.TEMPLATES.items()],
    }


class SettingsIn(BaseModel):
    glossary: str = ""


@app.get("/api/settings")
def get_settings() -> dict[str, str]:
    return {"glossary": db.get_setting("glossary")}


@app.put("/api/settings")
def put_settings(body: SettingsIn) -> dict[str, str]:
    db.set_setting("glossary", body.glossary.strip())
    return get_settings()


# ---------------- 録音データ ----------------

def _get_or_404(rec_id: str) -> dict[str, Any]:
    rec = db.get_recording(rec_id)
    if rec is None:
        raise HTTPException(404, "見つかりません")
    return rec


def _public(rec: dict[str, Any]) -> dict[str, Any]:
    rec = dict(rec)
    rec["audio_url"] = f"/media/{rec['audio_file']}" if rec.get("audio_file") else ""
    rec["queue_position"] = jobs.queue_position(rec["id"]) if rec["status"] == "queued" else 0
    return rec


@app.get("/api/recordings")
def list_recordings(q: str = "") -> list[dict[str, Any]]:
    out = []
    for r in db.list_recordings(q.strip()):
        r = _public(r)
        r.pop("summary", None)
        out.append(r)
    return out


@app.post("/api/recordings")
def upload(
    file: UploadFile = File(...),
    title: str = Form(""),
    language: str = Form("ja"),
    num_speakers: int = Form(0),
    source: str = Form("upload"),
) -> dict[str, Any]:
    name = file.filename or "audio"
    ext = Path(name).suffix.lower() or ".webm"
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, f"対応していない形式です: {ext}")
    rec = db.create_recording(
        title=title.strip() or Path(name).stem,
        source=source if source in ("upload", "record") else "upload",
        original_name=name,
        language=language,
        num_speakers=max(0, min(20, num_speakers)),
    )
    dst = jobs.rec_dir(rec["id"]) / f"original{ext}"
    with dst.open("wb") as f:
        shutil.copyfileobj(file.file, f, length=1024 * 1024)
    if dst.stat().st_size == 0:
        db.delete_recording(rec["id"])
        shutil.rmtree(dst.parent, ignore_errors=True)
        raise HTTPException(400, "ファイルが空です")
    jobs.enqueue(rec["id"])
    return _public(db.get_recording(rec["id"]))  # type: ignore[arg-type]


@app.get("/api/recordings/{rec_id}")
def get_recording(rec_id: str) -> dict[str, Any]:
    rec = _public(_get_or_404(rec_id))
    rec["segments"] = db.get_segments(rec_id)
    return rec


class RecordingPatch(BaseModel):
    title: Optional[str] = None
    speakers: Optional[dict[str, str]] = None
    memo: Optional[str] = None
    summary: Optional[str] = None


@app.patch("/api/recordings/{rec_id}")
def patch_recording(rec_id: str, body: RecordingPatch) -> dict[str, Any]:
    _get_or_404(rec_id)
    fields = body.model_dump(exclude_none=True)
    if "title" in fields:
        fields["title"] = fields["title"].strip() or "無題"
    db.update_recording(rec_id, **fields)
    return _public(_get_or_404(rec_id))


@app.delete("/api/recordings/{rec_id}")
def delete_recording(rec_id: str) -> dict[str, bool]:
    rec = _get_or_404(rec_id)
    if rec["status"] == "processing":
        raise HTTPException(409, "処理中は削除できません。完了後に削除してください")
    db.delete_recording(rec_id)
    shutil.rmtree(settings.audio_dir / rec_id, ignore_errors=True)
    return {"ok": True}


class RetranscribeIn(BaseModel):
    language: Optional[str] = None
    num_speakers: Optional[int] = None


@app.post("/api/recordings/{rec_id}/retranscribe")
def retranscribe(rec_id: str, body: RetranscribeIn) -> dict[str, Any]:
    rec = _get_or_404(rec_id)
    if rec["status"] in ("queued", "processing", "recording"):
        raise HTTPException(409, "処理中です")
    if jobs.original_path(rec_id) is None:
        raise HTTPException(400, "元の音声が残っていません")
    fields: dict[str, Any] = {}
    if body.language:
        fields["language"] = body.language
    if body.num_speakers is not None:
        fields["num_speakers"] = max(0, min(20, body.num_speakers))
    db.update_recording(rec_id, **fields)
    jobs.enqueue(rec_id)
    return _public(_get_or_404(rec_id))


class SegmentPatch(BaseModel):
    text: Optional[str] = None
    speaker: Optional[str] = None


@app.patch("/api/recordings/{rec_id}/segments/{seg_id}")
def patch_segment(rec_id: str, seg_id: int, body: SegmentPatch) -> dict[str, bool]:
    rec = _get_or_404(rec_id)
    fields = body.model_dump(exclude_none=True)
    if "speaker" in fields and fields["speaker"] not in rec["speakers"]:
        raise HTTPException(400, "不明な話者です")
    if not db.update_segment(rec_id, seg_id, **fields):
        raise HTTPException(404, "見つかりません")
    return {"ok": True}


@app.get("/api/recordings/{rec_id}/export")
def export(rec_id: str, fmt: str = "txt", time: int = 1, speaker: int = 1) -> Response:
    rec = _get_or_404(rec_id)
    if fmt not in exporters.FORMATS:
        raise HTTPException(400, "不明な形式です")
    mime, fn = exporters.FORMATS[fmt]
    segs = db.get_segments(rec_id)
    body = fn(rec, segs, bool(time), bool(speaker)) if fmt == "txt" else fn(rec, segs)
    filename = f"{rec['title']}.{fmt}"
    return Response(
        content=body if isinstance(body, bytes) else body.encode("utf-8"),
        media_type=mime,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


# ---------------- AI(Claude) ----------------

ERR_MARK = "\u0000ERROR:"


def _ai_stream(gen_factory, on_done) -> StreamingResponse:
    if not settings.ai_enabled:
        raise HTTPException(400, "AI機能は未設定です(管理者が ANTHROPIC_API_KEY を設定すると使えます)")

    def body():
        parts: list[str] = []
        try:
            for chunk in gen_factory():
                parts.append(chunk)
                yield chunk
        except ai.AIUnavailable as e:
            yield f"{ERR_MARK}{e}"
            return
        except Exception as e:  # pragma: no cover
            log.exception("AI処理失敗")
            yield f"{ERR_MARK}AI処理でエラーが発生しました: {e}"
            return
        on_done("".join(parts))

    return StreamingResponse(body(), media_type="text/plain; charset=utf-8",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _transcript(rec: dict[str, Any]) -> str:
    segs = db.get_segments(rec["id"])
    if not segs:
        raise HTTPException(400, "文字起こしがまだありません")
    return ai.transcript_text(segs, rec.get("speakers") or {})


class SummaryIn(BaseModel):
    template: str = "minutes"
    custom: str = ""


@app.post("/api/recordings/{rec_id}/summary")
def summary(rec_id: str, body: SummaryIn) -> StreamingResponse:
    rec = _get_or_404(rec_id)
    text = _transcript(rec)
    return _ai_stream(
        lambda: ai.summarize(rec["title"], text, body.template, body.custom),
        lambda out: db.update_recording(rec_id, summary=out, summary_template=body.template),
    )


class ChatIn(BaseModel):
    question: str


@app.get("/api/recordings/{rec_id}/chat")
def get_chat(rec_id: str) -> list[dict[str, Any]]:
    _get_or_404(rec_id)
    return db.get_chats(rec_id)


@app.delete("/api/recordings/{rec_id}/chat")
def clear_chat(rec_id: str) -> dict[str, bool]:
    _get_or_404(rec_id)
    db.clear_chats(rec_id)
    return {"ok": True}


@app.post("/api/recordings/{rec_id}/chat")
def chat(rec_id: str, body: ChatIn) -> StreamingResponse:
    rec = _get_or_404(rec_id)
    q = body.question.strip()
    if not q:
        raise HTTPException(400, "質問を入力してください")
    text = _transcript(rec)
    history = db.get_chats(rec_id)

    def done(answer: str) -> None:
        db.add_chat(rec_id, "user", q)
        db.add_chat(rec_id, "assistant", answer)

    return _ai_stream(lambda: ai.ask(rec["title"], text, history, q), done)


# ---------------- ライブ録音 ----------------

class LiveStartIn(BaseModel):
    title: str = ""
    language: str = "ja"
    num_speakers: int = 0


@app.post("/api/live/start")
def live_start(body: LiveStartIn) -> dict[str, Any]:
    rec = db.create_recording(
        title=body.title.strip(), source="live", status="recording", stage="録音中",
        language=body.language, num_speakers=max(0, min(20, body.num_speakers)),
    )
    return _public(rec)


@app.websocket("/api/live/{rec_id}/ws")
async def live_ws(ws: WebSocket, rec_id: str) -> None:
    if not _authed(ws.cookies):
        await ws.close(code=4401)
        return
    await live.handle(ws, rec_id)


# ---------------- 音声ファイル・画面 ----------------

@app.get("/media/{rec_id}/audio.mp3")
def media(rec_id: str) -> FileResponse:
    path = settings.audio_dir / rec_id / "audio.mp3"
    if "/" in rec_id or ".." in rec_id or not path.exists():
        raise HTTPException(404, "見つかりません")
    return FileResponse(path, media_type="audio/mpeg")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
