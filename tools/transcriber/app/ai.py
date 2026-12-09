"""Claude による要約・議事録作成・質問応答。

文字起こしテキストを Anthropic 社に送信します(音声は送りません)。
"""
from __future__ import annotations

import logging
from typing import Iterator

from .config import settings

log = logging.getLogger(__name__)

TEMPLATES: dict[str, dict[str, str]] = {
    "minutes": {
        "label": "議事録",
        "prompt": (
            "この会議の議事録を作成してください。次の見出しで構成します。\n"
            "## 概要(3行以内)\n## 議題と議論の内容\n## 決定事項\n## ToDo(担当者・期限が分かれば併記)\n## 保留・次回への持ち越し"
        ),
    },
    "summary": {
        "label": "要点まとめ",
        "prompt": "内容の要点を箇条書きで5〜10個にまとめ、最後に一文で全体の結論を書いてください。",
    },
    "todo": {
        "label": "ToDo抽出",
        "prompt": (
            "発言の中から、誰かがやると決まったこと・依頼されたことをすべて抜き出し、"
            "Markdownの表(タスク / 担当 / 期限 / 根拠となる発言の時刻)にしてください。"
            "担当や期限が不明な場合は「不明」と書きます。"
        ),
    },
    "sales": {
        "label": "商談メモ",
        "prompt": (
            "商談の記録として次の見出しでまとめてください。\n"
            "## 顧客の課題・ニーズ\n## 提案内容と顧客の反応\n## 予算・時期・決裁者\n## 懸念点\n## 次のアクション"
        ),
    },
    "interview": {
        "label": "インタビュー",
        "prompt": "質問と回答の組み立てで整理し、重要な発言はそのまま引用してください。最後に示唆を3つ挙げます。",
    },
}

_SYSTEM = """あなたは株式会社ネクストビジョンの社内アシスタントです。会議・商談・打合せの文字起こしを読み、日本語で正確にまとめます。

守ること:
- 文字起こしに書かれていない事実を作らない。推測するときは「(推測)」と明記する。
- 音声認識の誤変換と思われる語は、文脈から自然な語に直してよい。
- 発言者は文字起こしにある名前で呼ぶ。
- 根拠となる発言には [hh:mm:ss] の形で時刻を添える。
- 出力はMarkdown。前置きや挨拶は書かない。

以下が文字起こしです。
<transcript title="{title}">
{transcript}
</transcript>"""


class AIUnavailable(RuntimeError):
    pass


def fmt_time(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def transcript_text(segments: list[dict], speakers: dict[str, str]) -> str:
    lines = []
    for s in segments:
        name = speakers.get(s.get("speaker") or "", s.get("speaker") or "")
        lines.append(f"[{fmt_time(s['start'])}] {name}: {s['text']}")
    return "\n".join(lines)


def _client():
    if not settings.ai_enabled:
        raise AIUnavailable("AI機能は未設定です(ANTHROPIC_API_KEY を設定してください)")
    import anthropic
    return anthropic.Anthropic()


def _stream(system: str, messages: list[dict]) -> Iterator[str]:
    import anthropic

    client = _client()
    try:
        with client.beta.messages.stream(
            model=settings.claude_model,
            max_tokens=64000,
            system=system,
            messages=messages,
            output_config={"effort": settings.claude_effort},
            cache_control={"type": "ephemeral"},  # 同じ文字起こしへの質問を安く速く
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            for text in stream.text_stream:
                yield text
            final = stream.get_final_message()
            if final.stop_reason == "refusal":
                yield "\n\n(この内容にはAIが回答できませんでした)"
            elif final.stop_reason == "max_tokens":
                yield "\n\n(出力が長すぎるため途中で終了しました)"
    except anthropic.AuthenticationError as e:
        raise AIUnavailable("APIキーが正しくありません") from e
    except anthropic.RateLimitError as e:
        raise AIUnavailable("APIの利用上限に達しました。しばらく待ってから再実行してください") from e
    except anthropic.APIConnectionError as e:
        raise AIUnavailable("Claude APIに接続できませんでした") from e
    except anthropic.APIStatusError as e:
        raise AIUnavailable(f"Claude APIエラー ({e.status_code}): {e.message}") from e


def summarize(title: str, transcript: str, template: str, custom: str = "") -> Iterator[str]:
    if template == "custom":
        instruction = custom.strip() or TEMPLATES["minutes"]["prompt"]
    else:
        instruction = TEMPLATES.get(template, TEMPLATES["minutes"])["prompt"]
    system = _SYSTEM.format(title=title, transcript=transcript)
    return _stream(system, [{"role": "user", "content": instruction}])


def ask(title: str, transcript: str, history: list[dict], question: str) -> Iterator[str]:
    system = _SYSTEM.format(title=title, transcript=transcript) + (
        "\n\nユーザーはこの文字起こしについて質問します。簡潔に答え、根拠の時刻を添えてください。"
    )
    msgs = [{"role": h["role"], "content": h["content"]} for h in history if h["role"] in ("user", "assistant")]
    msgs.append({"role": "user", "content": question})
    return _stream(system, msgs)
