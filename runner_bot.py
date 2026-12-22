#!/usr/bin/env python3
"""
Script Runner Telegram Bot (Zero external dependencies - pure Python stdlib).
- Secret code `RAJSAHU890` -> Admin uploads a .py script directly in chat.
- Anyone can use: START, START <query>, PAUSE, RESUME, STOP.
- Auto-answers y/n prompts with `y`.
- Runs cleanly as a standalone script OR as a background daemon inside arcade_vault_bot.py.
"""

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

DEFAULT_TOKEN = "9217736693:AAG5f_a1o5nw6LOtH8ulT-1_x3gVxCvztVI"
TOKEN = os.getenv("RUNNER_BOT_TOKEN", DEFAULT_TOKEN).strip()
ADMIN_CODE = os.getenv("RUNNER_ADMIN_CODE", "RAJSAHU890").strip()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_PATH = os.path.join(BASE_DIR, "active_script.py")

API = f"https://api.telegram.org/bot{TOKEN}"
FILE_API = f"https://api.telegram.org/file/bot{TOKEN}"

YN_RE = re.compile(r"(\(y/n\)|\[y/n\]|y/n\s*[:?]|yes/no|\[Y/n\]|\[y/N\])", re.I)

# Per-chat state: chat_id -> {"proc": Popen, "paused": bool}
sessions = {}
awaiting_upload = set()
lock = threading.Lock()


def api_call(method, payload=None, timeout=40):
    url = f"{API}/{method}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send(chat_id, text):
    if not text:
        return
    for i in range(0, len(text), 3800):
        try:
            api_call("sendMessage", {"chat_id": chat_id, "text": text[i : i + 3800]}, timeout=15)
        except Exception:
            pass


def download_script(file_id):
    info = api_call("getFile", {"file_id": file_id}, timeout=20)
    if not info.get("ok"):
        raise RuntimeError(f"getFile failed: {info}")
    file_path = info["result"]["file_path"]
    url = f"{FILE_API}/{file_path}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        raw = resp.read()
    tmp_path = SCRIPT_PATH + ".tmp"
    with open(tmp_path, "wb") as f:
        f.write(raw)
    os.replace(tmp_path, SCRIPT_PATH)
    return len(raw)


def reader(p, chat_id):
    buf = ""
    last_send = time.time()
    try:
        while True:
            ch = p.stdout.read(1)
            if not ch:
                break
            buf += ch
            if YN_RE.search(buf[-40:]):
                try:
                    p.stdin.write("y\n")
                    p.stdin.flush()
                    send(chat_id, buf.strip() + " [AUTO -> y]")
                except Exception:
                    send(chat_id, buf.strip())
                buf = ""
                last_send = time.time()
                continue
            if len(buf) >= 1200 or (buf and ch == "\n" and time.time() - last_send > 0.8):
                send(chat_id, buf.strip())
                buf = ""
                last_send = time.time()
        if buf.strip():
            send(chat_id, buf.strip())
    finally:
        with lock:
            cur = sessions.get(chat_id)
            if cur and cur["proc"] is p:
                rc = p.poll()
                sessions.pop(chat_id, None)
                send(chat_id, f"Script finished (exit {rc}).")


def start_script(chat_id, query=None):
    if not os.path.exists(SCRIPT_PATH):
        send(chat_id, "Abhi koi script set nahi hai. Admin pehle RAJSAHU890 bhej kar script upload kare.")
        return
    with lock:
        cur = sessions.get(chat_id)
        if cur and cur["proc"].poll() is None:
            send(chat_id, "Aapki script pehle se chal rahi hai. PAUSE ya STOP bhejo.")
            return
        try:
            proc = subprocess.Popen(
                [sys.executable, "-u", SCRIPT_PATH],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                start_new_session=True,
            )
        except Exception as e:
            send(chat_id, f"Script start error: {e}")
            return
        sessions[chat_id] = {"proc": proc, "paused": False}
        threading.Thread(target=reader, args=(proc, chat_id), daemon=True).start()
        if query:
            try:
                proc.stdin.write(query + "\n")
                proc.stdin.flush()
                send(chat_id, f"Started with query: {query}")
            except Exception as e:
                send(chat_id, f"Query error: {e}")
        else:
            send(chat_id, "Script START ho gayi! Ab apni query bhejo:")


def control(chat_id, action):
    with lock:
        cur = sessions.get(chat_id)
        if not cur or cur["proc"].poll() is not None:
            sessions.pop(chat_id, None)
            send(chat_id, "Koi script nahi chal rahi.")
            return
        proc = cur["proc"]
        try:
            pgid = os.getpgid(proc.pid)
        except Exception:
            pgid = None

        if action == "STOP":
            try:
                if pgid is not None:
                    os.killpg(pgid, signal.SIGKILL)
                else:
                    proc.kill()
            except Exception:
                pass
            sessions.pop(chat_id, None)
            send(chat_id, "Script STOP kar di.")
        elif action == "PAUSE":
            if cur["paused"]:
                send(chat_id, "Script pehle se PAUSE hai.")
                return
            if pgid is not None:
                os.killpg(pgid, signal.SIGSTOP)
            cur["paused"] = True
            send(chat_id, "Script PAUSE ho gayi.")
        elif action == "RESUME":
            if not cur["paused"]:
                send(chat_id, "Script pehle se chal rahi hai.")
                return
            if pgid is not None:
                os.killpg(pgid, signal.SIGCONT)
            cur["paused"] = False
            send(chat_id, "Script RESUME ho gayi.")


def handle_message(msg):
    chat_id = msg["chat"]["id"]

    # Document upload handling for admin
    if "document" in msg:
        with lock:
            is_admin_waiting = chat_id in awaiting_upload
        if is_admin_waiting:
            doc = msg["document"]
            fname = doc.get("file_name", "")
            if not fname.lower().endswith(".py"):
                send(chat_id, "Sirf .py file bhejo!")
                return
            try:
                size = download_script(doc["file_id"])
                with lock:
                    awaiting_upload.discard(chat_id)
                send(chat_id, f"Script save ho gayi ({fname}, {size} bytes)! Ab koi bhi START bhej kar ise use kar sakta hai.")
            except Exception as e:
                send(chat_id, f"Upload error: {e}")
            return

    text = msg.get("text", "").strip()
    if not text:
        return
    up = text.upper()

    if text == ADMIN_CODE:
        with lock:
            awaiting_upload.add(chat_id)
        send(chat_id, "Admin verified! Ab apni .py script file upload karke bhejo (document ke roop me).")
        return

    if up in ("START", "/START"):
        start_script(chat_id)
    elif up.startswith("START "):
        start_script(chat_id, text[6:].strip())
    elif up in ("STOP", "PAUSE", "RESUME"):
        control(chat_id, up)
    else:
        with lock:
            cur = sessions.get(chat_id)
        if cur and cur["proc"].poll() is None:
            try:
                cur["proc"].stdin.write(text + "\n")
                cur["proc"].stdin.flush()
                send(chat_id, f"Query bhej di: {text}")
            except Exception as e:
                send(chat_id, f"Input error: {e}")
        else:
            send(chat_id, "Commands: START | START <query> | PAUSE | RESUME | STOP")


def run_polling():
    if not TOKEN:
        print("[runner_bot] RUNNER_BOT_TOKEN not set; skipping.")
        return
    offset = 0
    print("[runner_bot] Running...")
    while True:
        try:
            q = urllib.parse.urlencode({"offset": offset, "timeout": 30})
            res = api_call(f"getUpdates?{q}", timeout=40)
            for u in res.get("result", []):
                offset = u["update_id"] + 1
                m = u.get("message")
                if m:
                    handle_message(m)
        except Exception as e:
            print("[runner_bot] Poll error:", e)
            time.sleep(3)


def start_in_background():
    t = threading.Thread(target=run_polling, name="RunnerBotThread", daemon=True)
    t.start()
    return t


if __name__ == "__main__":
    run_polling()
