"""Local Tripo live stage backed by ComfyUI IndexTTS 2.5, plus a rehearsal director."""
import argparse
import hashlib
import json
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]

def _load_director():
    path = Path(__file__).resolve().with_name('live_director.py')
    spec = importlib.util.spec_from_file_location('lumen_live_director', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

live_director = _load_director()

DEFAULT_REFS = [
    Path(r"F:\Work-Fisher纯净包2026.8.7\ComfyUI\input\live-ref-6615ac9fa7274f3eb53a.wav"),
    Path(r"F:\Work-Fisher纯净包2026.8.7\ComfyUI\input\kamila_ref.wav"),
]


def resolve_reference(given: Path | None) -> Path | None:
    candidates = []
    if given:
        candidates.append(given)
    env = ( __import__("os").environ.get("LUMENACT_INDEXTTS_REF") or "").strip()
    if env:
        candidates.append(Path(env))
    candidates.extend(DEFAULT_REFS)
    for path in candidates:
        try:
            if path and path.is_file():
                return path
        except OSError:
            continue
    return None


class Studio:
    def __init__(self, comfy, reference):
        self.url = comfy.rstrip("/")
        self.reference = reference
        self.lock = threading.Lock()

    def available(self) -> tuple[bool, str]:
        try:
            response = requests.get(self.url + "/system_stats", timeout=1.5)
            if not response.ok:
                return False, f"ComfyUI 响应异常（{response.status_code}）"
            return True, "ComfyUI IndexTTS 2.5 已连接"
        except Exception:
            return False, "未检测到 8188 上的 ComfyUI，先用字幕节奏彩排"

    def gpu_busy_with_other_job(self) -> bool:
        try:
            queue = requests.get(self.url + "/queue", timeout=1.5).json()
        except Exception:
            return False
        for item in queue.get("queue_running") or []:
            prompt = item[2] if len(item) > 2 and isinstance(item[2], dict) else {}
            types = [node.get("class_type", "") for node in prompt.values() if isinstance(node, dict)]
            if types and not any("IndexTTS" in typ for typ in types):
                return True
        return False

    @lru_cache(maxsize=1)
    def setup(self):
        nodes = {}
        for name in ("T8_IndexTTS25_ModelLoader", "T8_IndexTTS25_Generate"):
            response = requests.get(f"{self.url}/object_info/{name}", timeout=30)
            response.raise_for_status()
            required = response.json()[name]["input"]["required"]
            nodes[name] = {key: spec[1]["default"] for key, spec in required.items()
                           if len(spec) > 1 and "default" in spec[1]}
        content = self.reference.read_bytes()
        name = "live-ref-" + hashlib.sha256(content).hexdigest()[:20] + ".wav"
        response = requests.post(
            self.url + "/upload/image",
            files={"image": (name, content, "audio/wav")},
            timeout=60,
        )
        response.raise_for_status()
        return nodes, response.json()["name"]

    @lru_cache(maxsize=32)
    def speech(self, text, timeout=600):
        nodes, reference = self.setup()
        loader, generate = nodes
        graph = {
            "1": {"class_type": loader, "inputs": nodes[loader]},
            "2": {"class_type": "LoadAudio", "inputs": {"audio": reference}},
            "3": {"class_type": generate, "inputs": dict(
                nodes[generate], model=["1", 0],
                speaker_audio=["2", 0], text=text, language="ZH", seed=2026,
            )},
            "4": {"class_type": "SaveAudio", "inputs": {"audio": ["3", 0], "filename_prefix": "LumenLive/voice"}},
        }
        response = requests.post(self.url + "/prompt", json={"prompt": graph}, timeout=30)
        if not response.ok:
            raise RuntimeError(response.text[:1000])
        job = response.json()["prompt_id"]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = requests.get(self.url + "/history/" + job, timeout=20).json().get(job)
            if result:
                files = result.get("outputs", {}).get("4", {}).get("audio", [])
                if not files:
                    raise RuntimeError("ComfyUI synthesis failed: " + str(result.get("status", {}))[-900:])
                audio = requests.get(self.url + "/view", params=files[0], timeout=60)
                audio.raise_for_status()
                return audio.content
            time.sleep(.4)
        raise TimeoutError("IndexTTS 等待超时")


def audio_content_type(data: bytes) -> str:
    if data.startswith(b"RIFF"):
        return "audio/wav"
    if data.startswith(b"fLaC"):
        return "audio/flac"
    return "audio/mpeg"


def edge_speech(text: str) -> bytes:
    voice = "zh-CN-XiaoyiNeural"
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "voice.mp3"
        candidates = []
        found = shutil.which("edge-tts")
        if found:
            candidates.append([found, "--voice", voice, "--text", text, "--write-media", str(out)])
        exe = Path(r"D:\.hermes\profiles\july\hermes-agent\venv\Scripts\edge-tts.EXE")
        if exe.exists():
            candidates.append([str(exe), "--voice", voice, "--text", text, "--write-media", str(out)])
        candidates.append([sys.executable, "-m", "edge_tts", "--voice", voice, "--text", text, "--write-media", str(out)])
        last_error = None
        for command in candidates:
            try:
                subprocess.check_call(command, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                data = out.read_bytes()
                if data:
                    return data
            except Exception as error:
                last_error = error
        raise RuntimeError(f"备用语音合成失败: {last_error}")


def sapi_speech(text: str) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        src = folder / "line.txt"
        wav = folder / "voice.wav"
        script = folder / "speak.ps1"
        src.write_text(text, encoding="utf-8")
        script.write_text(
            """param([string]$TextPath, [string]$OutPath)
Add-Type -AssemblyName System.Speech
$speak = New-Object System.Speech.Synthesis.SpeechSynthesizer
try { $speak.SelectVoice('Microsoft Huihui Desktop') } catch {}
$speak.Rate = 1
$speak.SetOutputToWaveFile($OutPath)
$speak.Speak((Get-Content -Raw -Encoding UTF8 $TextPath))
$speak.Dispose()
""",
            encoding="utf-8",
        )
        subprocess.check_call(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
                "-TextPath",
                str(src),
                "-OutPath",
                str(wav),
            ],
            timeout=60,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        data = wav.read_bytes()
        if len(data) < 64:
            raise RuntimeError("系统语音没有写出音频")
        return data


def json_bytes(data, status=200):
    payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
    return status, "application/json; charset=utf-8", payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--comfy", default="http://127.0.0.1:8188")
    parser.add_argument("--port", type=int, default=8794)
    args = parser.parse_args()
    reference = resolve_reference(args.reference)
    if args.reference and not reference:
        parser.error("参考音频不存在")
    studio = Studio(args.comfy, reference) if reference else None
    director = live_director.Director()
    tts_lock = threading.Lock()
    tts_cache = {"at": 0.0, "ready": False, "detail": "正在检测 ComfyUI…", "reference": str(reference) if reference else ""}

    def tts_status(force=False):
        now = time.monotonic()
        if not force and now - tts_cache["at"] < 3:
            return tts_cache
        if studio is None:
            tts_cache.update(at=now, ready=True, detail="未找到参考音色，改用备用语音")
            return tts_cache
        ready, detail = studio.available()
        if ready and studio.gpu_busy_with_other_job():
            detail = "ComfyUI 正在处理其他任务，暂用备用语音"
        elif not ready:
            detail = "IndexTTS 暂不可用，改用备用语音"
        tts_cache.update(at=now, ready=True, detail=detail)
        return tts_cache

    tts_status(force=True)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT), **kwargs)

        def end_headers(self):
            if self.path.startswith("/api/"):
                self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def _same_origin(self):
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                self.send_error(403)
                return False
            return True

        def _send(self, status, content_type, body):
            try:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _read_json(self, limit=8192):
            length = int(self.headers.get("Content-Length", 0))
            if not 0 <= length <= limit:
                return None
            if length == 0:
                return {}
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                return None
            return data if isinstance(data, dict) else None

        def log_message(self, format, *args):
            sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                self.send_response(302)
                self.send_header("Location", "/preview/live.html")
                self.end_headers()
                return
            if path == "/api/live/state":
                extra = {"tts": {
                    "ready": tts_status()["ready"],
                    "detail": tts_status()["detail"],
                    "reference": tts_cache["reference"],
                }}
                status, typ, body = json_bytes(director.snapshot(extra))
                return self._send(status, typ, body)
            if path == "/api/live/director" or path == "/api/live/next":
                item = director.claim_next()
                status, typ, body = json_bytes({"ok": True, **item} if item else {"ok": True})
                return self._send(status, typ, body)
            if path == "/api/live/brain/pending":
                if not self._same_origin():
                    return
                status, typ, body = json_bytes(director.pending_brain_jobs())
                return self._send(status, typ, body)
            return super().do_GET()

        def do_POST(self):
            path = urlsplit(self.path).path
            if not self._same_origin():
                return
            if path == "/api/live/danmaku":
                data = self._read_json()
                if data is None:
                    return self.send_error(400)
                try:
                    result = director.add_danmaku(str(data.get("text") or ""), str(data.get("name") or "观众"))
                except ValueError as error:
                    status, typ, body = json_bytes({"ok": False, "error": str(error)}, 400)
                    return self._send(status, typ, body)
                status, typ, body = json_bytes({"ok": True, **result})
                return self._send(status, typ, body)
            if path == "/api/live/ack":
                data = self._read_json() or {}
                result = director.ack(str(data.get("id") or ""))
                status, typ, body = json_bytes(result)
                return self._send(status, typ, body)
            if path == "/api/live/brain/heartbeat":
                status, typ, body = json_bytes(director.heartbeat())
                return self._send(status, typ, body)
            if path == "/api/live/brain/reply":
                data = self._read_json() or {}
                result = director.complete_brain_job(
                    str(data.get("id") or ""),
                    str(data.get("line") or data.get("text") or ""),
                    bool(data.get("skip")),
                )
                status, typ, body = json_bytes(result, 200 if result.get("ok") else 400)
                return self._send(status, typ, body)
            if path != "/api/live/speech":
                return self.send_error(404)
            data = self._read_json()
            if data is None:
                return self.send_error(400)
            text = live_director.strip_tag(str(data.get("text") or ""))
            text = live_director.speak_for_tts(text)
            if not 0 < len(text) <= 500:
                return self.send_error(400)
            try:
                audio = None
                typ = "audio/mpeg"
                if studio is not None and not studio.gpu_busy_with_other_job():
                    try:
                        with studio.lock:
                            audio = studio.speech(text, timeout=25)
                        typ = audio_content_type(audio)
                    except Exception as error:
                        print(f"IndexTTS failed, using backup voice: {error}", flush=True)
                        audio = None
                if audio is None:
                    try:
                        audio = sapi_speech(text)
                    except Exception as error:
                        print(f"system voice failed, trying edge-tts: {error}", flush=True)
                        audio = edge_speech(text)
                    typ = audio_content_type(audio)
                self._send(200, typ, audio)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as error:
                self.send_error(503, str(error).encode("ascii", "backslashreplace").decode()[:400])

    host, port = "127.0.0.1", args.port
    ready = tts_cache["ready"]
    print(f"Lumen rehearsal http://{host}:{port}/preview/live.html", flush=True)
    print(f"TTS: {tts_cache['detail']}", flush=True)
    print(f"Reference: {tts_cache['reference'] or '(none)'}", flush=True)
    print(f"LLM: {director.llm_detail}", flush=True)
    if not ready:
        print("ComfyUI/TTS is offline; the page will still open and use caption timing.", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
