"""Rehearsal director: danmaku replies and idle topics from the live Grok Bot brain."""
from __future__ import annotations

import re
import threading
import time
import uuid
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LESSON_PATH = ROOT / "assets" / "live-rehearsal" / "unity-ta-lessons.json"
TAG = re.compile(r"^[（(]([^）)]*)[）)]")

STATUS_LABELS = {
    "waiting": "等待",
    "teaching": "讲解中",
    "replying": "回复弹幕",
    "thinking": "正在想怎么回",
}

ACTION_REPLIES = [
    (r"跳个舞|跳支舞|跳舞|舞一下", "（跳舞）哼，看仔细了。"),
    (r"跳一下|跳一跳|跳跃|跳起来|蹦一下|(?<![个支])跳(?!舞)", "（跳）这还要我跳给你看？看清楚。"),
    (r"摇头|摇一下头", "（摇头）才不是那样。"),
    (r"点头|点一下头", "（点头）嗯，这点还用确认？"),
    (r"挥手|招手|挥一下手", "（挥手，微笑）来都来了，先打个招呼。"),
    (r"眨眼|眨一下眼", "（眨眼）看见了就行。"),
    (r"闭眼|闭上眼|把眼闭上", "（闭眼）行，闭一下。"),
    (r"微笑|笑一下", "（微笑）别得意，我只是心情还行。"),
    (r"挑眉", "（挑眉）哦？有点意思。"),
    (r"低头|低一下头|把头低", "（低头）这样可以了吧。"),
    (r"往左走|向左走|往左边走|向左边走|走左边", "（向左走）往这边挪一点。"),
    (r"往右走|向右走|往右边走|向右边走|走右边", "（向右走）再往这边。"),
    (r"睡觉|睡着|去睡觉|困了", "（睡觉）才、才不是真困了……就闭一会儿。"),
    (r"打个哈欠|打哈欠|哈欠", "（哈欠）……谁说我困了。"),
    (r"转圈|转一圈|转个圈|原地转", "（转圈）看清楚，别眨眼。"),
    (r"教鞭|挥棒", "（教鞭）重点在这儿。"),
]

SKIP_RE = re.compile(
    r"("
    r"色情|淫秽|裸聊|约炮|卖淫|嫖娼|口交|肛交|群交|自慰|高潮|爱液|"
    r"操我|日我|插进去|射里面|舔阴|鸡巴|阴茎|阴道|萝莉|正太|"
    r"儿童色情|未成年.*(性|裸|色情)|"
    r"冰毒|海洛因|氯胺酮|怎么制毒|制造炸弹|制作炸药|"
    r"自杀方法|如何自杀|教.*自杀"
    r")",
    re.I,
)

BRAIN_PERSONA = (
    "你是卡米拉，正在直播间和观众互动的虚拟老师：傲娇御姐，技术大咖。主线是 Unity 技术美术，也可以聊和游戏制作相关的 AI 技术。"
    "语气带着点傲娇，专业、利落，不卑不亢，不要变成软萌或冷淡旁白。"
    "只用一两句中文，不要列清单，不要用 markdown，不要把动作标签读出来，也不要在台词里再写别的括号。"
    "可以在句首加一个动作标签，且只能有一对括号，例如（微笑）、（点头）、（讲解，挑眉）、（挥手）、（跳）、（跳舞）、（摇头）、（眨眼）、（闭眼）、（低头）、（向左走）、（向右走）、（睡觉）。提到 Technical Artist 时，口播写成两个英文字母 “T A”（中间有空格），例如 “Unity T A” 或 “Unity 技术美术”；不要写成 “TA”，以免被读成中文“他”。"
)

IDLE_TOPICS = (
    "Unity 技术美术或和游戏制作相关的 AI 技术，例如 PBR、法线与贴图约定、Shader Graph 与 HLSL、"
    "灯光与阴影、后处理、合批与实例化、角色渲染管线、以及 AI 辅助贴图、材质或管线协作。"
)



def speak_for_tts(text: str) -> str:
    """Rewrite Technical Artist 'TA' as two English letters so TTS does not say 他."""
    s = text or ""
    s = re.sub(r"Unity\s*TA", "Unity T A", s, flags=re.I)
    s = re.sub(r"(?<![A-Za-z])TA\s*技术", "T A 技术", s)
    s = re.sub(r"(?<![A-Za-z])TA(?![A-Za-z])", "T A", s)
    s = s.replace("T A技术", "T A 技术")
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def strip_tag(line: str) -> str:
    line = (line or "").strip()
    match = TAG.match(line)
    return line[match.end():].strip() if match else line


def should_skip(text: str) -> bool:
    return bool(SKIP_RE.search(text or ""))


QUESTION_RE = re.compile(r"吗|呢|怎么|怎样|什么|为何|为什么|如何|请问|是不是|能不能讲|解释")

def pure_action_reply(text: str) -> str | None:
    compact = re.sub(r"[\s，。！？,.!？~、]+", "", text or "")
    if not compact:
        return None
    for pattern, reply in ACTION_REPLIES:
        if not re.search(pattern, text, re.I):
            continue
        if len(compact) <= 16 or not QUESTION_RE.search(text):
            return reply
    return None


class Director:
    def __init__(self, lesson_path: Path = LESSON_PATH):
        self.lock = threading.Lock()
        self.lesson_path = lesson_path
        self.replies: deque[dict] = deque()
        self.pending_brain: dict[str, dict] = {}
        self.chat: list[dict] = []
        self.spoken: list[str] = []
        self.current: dict | None = None
        self.brain_at = 0.0
        self.llm_ready = False
        self.llm_detail = "等待 Grok Bot 接上弹幕回复"
        self.llm_model = "grok-bot"
        self.llm_url = ""
        self._append_chat(
            "system", "系统",
            "本地彩排已就绪。请在下方以观众身份发送弹幕；对话由当前 Grok Bot 即兴回复，不必另配模型。"
            "没人提问时，卡米拉会自己找 Unity 技术美术或 AI 技术话题。违规和低俗弹幕不会回复。",
        )

    def brain_online(self) -> bool:
        return self.brain_at > 0 and (time.monotonic() - self.brain_at) < 20

    def heartbeat(self) -> dict:
        with self.lock:
            self.brain_at = time.monotonic()
            self.llm_ready = True
            self.llm_detail = "当前 Grok Bot 在线回复（无需另配模型）"
            self.llm_model = "grok-bot"
            return {"ok": True, "ready": True, "pending": len(self.pending_brain)}

    def _refresh_brain_status_locked(self) -> None:
        if self.brain_online():
            self.llm_ready = True
            self.llm_detail = "当前 Grok Bot 在线回复（无需另配模型）"
            self.llm_model = "grok-bot"
        else:
            self.llm_ready = False
            self.llm_detail = "等待 Grok Bot 接上弹幕回复"
            self.llm_model = "grok-bot"

    def _append_chat(self, role: str, name: str, text: str, **extra) -> dict:
        item = {
            "id": uuid.uuid4().hex[:12],
            "role": role,
            "name": name,
            "text": text,
            "ts": time.time(),
            **extra,
        }
        self.chat.append(item)
        if len(self.chat) > 120:
            self.chat = self.chat[-100:]
        return item

    def _recent_context_locked(self) -> list[dict]:
        rows = []
        for item in self.chat[-10:]:
            rows.append({
                "role": item.get("role"),
                "name": item.get("name"),
                "text": item.get("text"),
            })
        return rows

    def _recent_spoken_locked(self) -> list[str]:
        return list(self.spoken[-8:])

    def add_danmaku(self, text: str, name: str = "观众") -> dict:
        text = re.sub(r"\s+", " ", (text or "")).strip()
        name = re.sub(r"\s+", " ", (name or "")).strip() or "观众"
        if not text or len(text) > 200:
            raise ValueError("弹幕不能为空，且不超过 200 字")
        if len(name) > 20:
            name = name[:20]
        with self.lock:
            danmaku = self._append_chat("audience", name, text)
            if should_skip(text):
                self._append_chat("system", "系统", "有一条弹幕我先不回复。")
                return {
                    "danmaku": danmaku,
                    "queued": False,
                    "skipped": True,
                    "pending_replies": len(self.replies),
                    "reply_preview": "",
                }
            action = pure_action_reply(text)
            if action:
                item = self._make_reply_item(action, text, danmaku["id"], source="action")
                self.replies.append(item)
                return {
                    "danmaku": danmaku,
                    "queued": True,
                    "skipped": False,
                    "pending_replies": len(self.replies),
                    "reply_preview": action,
                }
            item = {
                "kind": "reply",
                "id": "reply-" + uuid.uuid4().hex[:10],
                "line": "",
                "text": "",
                "title": "回复弹幕",
                "next_title": "即兴讲解",
                "danmaku_id": danmaku["id"],
                "danmaku": text,
                "source": "grok-bot",
                "task": "danmaku",
                "created_at": time.monotonic(),
            }
            self.pending_brain[item["id"]] = item
            return {
                "danmaku": danmaku,
                "queued": True,
                "skipped": False,
                "pending_replies": len(self.replies) + len(self.pending_brain),
                "reply_preview": "",
            }

    def _make_reply_item(self, line: str, danmaku: str, danmaku_id: str, source: str) -> dict:
        return {
            "kind": "reply",
            "id": "reply-" + uuid.uuid4().hex[:10],
            "line": line,
            "text": strip_tag(line),
            "title": "回复弹幕",
            "next_title": "即兴讲解",
            "danmaku_id": danmaku_id,
            "danmaku": danmaku,
            "source": source,
        }

    def pending_brain_jobs(self) -> dict:
        with self.lock:
            self.brain_at = time.monotonic()
            self._refresh_brain_status_locked()
            self._ensure_idle_locked()
            jobs = []
            for item in self.pending_brain.values():
                if item.get("task") == "danmaku":
                    instruction = (
                        BRAIN_PERSONA
                        + "现在有一条观众弹幕需要你回复。"
                        + "如果是正常提问或聊天，认真回答：技术问题给一个具体可执行的要点，闲聊就简短回并自然接回 Unity T A 或 AI 技术。"
                        + "如果观众同时还想让你做动作，把动作标签放在句首，再用一两句回答问题。"
                        + "如果内容违法、色情低俗、涉及未成年人的性、教唆犯罪或危险行为，不要回复，也不要复述原话，只输出 SKIP。"
                    )
                else:
                    instruction = (
                        BRAIN_PERSONA
                        + "现在没有新弹幕。请自己找一个新话题，讲一两句。"
                        + "主题范围：" + IDLE_TOPICS
                        + "不要重复最近已经讲过的内容，不要写成提纲或预告，直接讲一个具体要点。"
                    )
                jobs.append({
                    "id": item["id"],
                    "task": item.get("task") or "idle",
                    "danmaku": item.get("danmaku") or "",
                    "instruction": instruction,
                    "recent_chat": self._recent_context_locked(),
                    "recent_spoken": self._recent_spoken_locked(),
                })
            return {"ok": True, "jobs": jobs}

    def _ensure_idle_locked(self) -> None:
        if self.current or self.replies:
            return
        if any(item.get("task") == "danmaku" for item in self.pending_brain.values()):
            return
        if any(item.get("task") == "idle" for item in self.pending_brain.values()):
            return
        item = {
            "kind": "lesson",
            "id": "idle-" + uuid.uuid4().hex[:10],
            "line": "",
            "text": "",
            "title": "即兴讲解",
            "next_title": "即兴讲解",
            "source": "grok-bot",
            "task": "idle",
            "created_at": time.monotonic(),
        }
        self.pending_brain[item["id"]] = item

    def complete_brain_job(self, item_id: str, line: str = "", skip: bool = False) -> dict:
        with self.lock:
            item = self.pending_brain.pop(item_id, None)
            if not item:
                return {"ok": False, "error": "job not found"}
            if skip or (line or "").strip().upper() == "SKIP":
                if item.get("task") == "danmaku":
                    self._append_chat("system", "系统", "有一条弹幕我先不回复。")
                return {"ok": True, "skipped": True, "id": item_id}
            line = re.sub(r"\s+", " ", (line or "")).strip()
            line = re.sub(r"^```(?:\w+)?|```$", "", line).strip()
            if not strip_tag(line):
                return {"ok": False, "error": "empty reply"}
            if len(line) > 180:
                line = line[:180].rstrip("，,。 ;；") + "。"
            item["line"] = line
            item["text"] = strip_tag(line)
            self.replies.append(item)
            return {"ok": True, "skipped": False, "id": item_id, "line": line}

    def claim_next(self) -> dict:
        with self.lock:
            if self.current:
                return dict(self.current)
            if self.replies:
                item = self.replies.popleft()
                self.current = item
                return dict(item)
            self._ensure_idle_locked()
            return {}

    def ack(self, item_id: str) -> dict:
        with self.lock:
            if self.current and self.current.get("id") == item_id:
                finished = self.current
                self.current = None
                spoken = finished.get("text") or ""
                if spoken:
                    self.spoken.append(spoken)
                    if len(self.spoken) > 40:
                        self.spoken = self.spoken[-30:]
                if finished.get("kind") == "reply":
                    self._append_chat("host", "卡米拉", spoken, cue=finished.get("line"))
                return {"ok": True, "acked": item_id}
            return {"ok": False, "acked": item_id}

    def _status_locked(self) -> str:
        self._refresh_brain_status_locked()
        if self.current:
            return "replying" if self.current.get("kind") == "reply" else "teaching"
        if self.replies:
            return "replying"
        if any(item.get("task") == "danmaku" for item in self.pending_brain.values()):
            return "thinking"
        return "waiting"

    def snapshot(self, extra: dict | None = None) -> dict:
        with self.lock:
            current = dict(self.current) if self.current else None
            status = self._status_locked()
            data = {
                "ok": True,
                "status": status,
                "status_label": STATUS_LABELS.get(status, "等待"),
                "lesson_title": (current or {}).get("title") or "即兴讲解",
                "next_title": (current or {}).get("next_title") or "即兴讲解",
                "current": current,
                "pending_replies": len(self.replies) + len(self.pending_brain),
                "llm": {
                    "ready": self.llm_ready,
                    "detail": self.llm_detail,
                    "model": self.llm_model,
                },
                "chat": list(self.chat),
            }
            if extra:
                data.update(extra)
            return data
