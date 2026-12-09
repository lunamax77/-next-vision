"""書き出し: txt / md / srt / vtt / docx / json"""
from __future__ import annotations

import io
import json
import time

from .ai import fmt_time


def _name(seg: dict, speakers: dict) -> str:
    return speakers.get(seg.get("speaker") or "", seg.get("speaker") or "")


def _ts(sec: float, sep: str) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _date(rec: dict) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(rec["created_at"]))


def to_txt(rec: dict, segs: list[dict], with_time: bool = True, with_speaker: bool = True) -> str:
    sp = rec.get("speakers") or {}
    out = [rec["title"], f"日時: {_date(rec)}  長さ: {fmt_time(rec.get('duration') or 0)}", ""]
    for s in segs:
        head = []
        if with_time:
            head.append(f"[{fmt_time(s['start'])}]")
        if with_speaker and _name(s, sp):
            head.append(f"{_name(s, sp)}:")
        out.append((" ".join(head) + " " if head else "") + s["text"])
    return "\n".join(out) + "\n"


def to_md(rec: dict, segs: list[dict]) -> str:
    sp = rec.get("speakers") or {}
    out = [f"# {rec['title']}", "", f"- 日時: {_date(rec)}", f"- 長さ: {fmt_time(rec.get('duration') or 0)}"]
    names = sorted({_name(s, sp) for s in segs if _name(s, sp)})
    if names:
        out.append(f"- 参加者: {'、'.join(names)}")
    if rec.get("memo"):
        out += ["", "## メモ", "", rec["memo"]]
    if rec.get("summary"):
        out += ["", "## AI要約", "", rec["summary"].strip()]
    out += ["", "## 文字起こし", ""]
    for s in segs:
        out.append(f"**{_name(s, sp)}** `{fmt_time(s['start'])}`  ")
        out.append(s["text"])
        out.append("")
    return "\n".join(out)


def to_srt(rec: dict, segs: list[dict]) -> str:
    sp = rec.get("speakers") or {}
    out = []
    for i, s in enumerate(segs, 1):
        name = _name(s, sp)
        out += [str(i), f"{_ts(s['start'], ',')} --> {_ts(s['end'], ',')}", (f"{name}: " if name else "") + s["text"], ""]
    return "\n".join(out)


def to_vtt(rec: dict, segs: list[dict]) -> str:
    sp = rec.get("speakers") or {}
    out = ["WEBVTT", ""]
    for s in segs:
        name = _name(s, sp)
        text = f"<v {name}>{s['text']}" if name else s["text"]
        out += [f"{_ts(s['start'], '.')} --> {_ts(s['end'], '.')}", text, ""]
    return "\n".join(out)


def to_json(rec: dict, segs: list[dict]) -> str:
    sp = rec.get("speakers") or {}
    data = {
        "title": rec["title"], "created_at": _date(rec), "duration": rec.get("duration"),
        "speakers": sp, "summary": rec.get("summary") or "", "memo": rec.get("memo") or "",
        "segments": [
            {"start": s["start"], "end": s["end"], "speaker": _name(s, sp), "text": s["text"]} for s in segs
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def to_docx(rec: dict, segs: list[dict]) -> bytes:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    sp = rec.get("speakers") or {}
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Yu Gothic"
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Yu Gothic")
    style.font.size = Pt(10.5)

    doc.add_heading(rec["title"], level=1)
    doc.add_paragraph(f"日時: {_date(rec)}    長さ: {fmt_time(rec.get('duration') or 0)}")
    if rec.get("memo"):
        doc.add_heading("メモ", level=2)
        doc.add_paragraph(rec["memo"])
    if rec.get("summary"):
        doc.add_heading("AI要約", level=2)
        for line in rec["summary"].splitlines():
            t = line.strip()
            if not t:
                continue
            if t.startswith("#"):
                doc.add_heading(t.lstrip("#").strip(), level=3)
            elif t.startswith(("- ", "* ")):
                doc.add_paragraph(t[2:], style="List Bullet")
            else:
                doc.add_paragraph(t.replace("**", ""))
    doc.add_heading("文字起こし", level=2)
    for s in segs:
        p = doc.add_paragraph()
        r = p.add_run(f"{_name(s, sp)}  ")
        r.bold = True
        r2 = p.add_run(fmt_time(s["start"]))
        r2.font.size = Pt(8)
        r2.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
        doc.add_paragraph(s["text"])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


FORMATS = {
    "txt": ("text/plain; charset=utf-8", to_txt),
    "md": ("text/markdown; charset=utf-8", to_md),
    "srt": ("application/x-subrip; charset=utf-8", to_srt),
    "vtt": ("text/vtt; charset=utf-8", to_vtt),
    "json": ("application/json; charset=utf-8", to_json),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", to_docx),
}
