#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qwen_worker.py — 本地 Qwen（127.0.0.1:8770，OpenAI 兼容）通用调用模块。

契约（2026-12-18 · Router/Worker 分工）：
  * 只有 qwen-worker 可调 8770；本模块是唯一入口。
  * 单并发：进程内 threading.Lock + 跨进程 fcntl.flock（锁文件 /tmp/qwen_worker.lock）。
  * body: model="local", temperature=0, chat_template_kwargs={"enable_thinking": False}
  * timeout=300s；最多 3 次尝试（默认间隔 5s、10s）。
  * 返回文本（已 strip）；耗时写入 工作文件/团队/日志_qwen.md。
  * 失败时 ask() 返回 ""（不抛异常），ask_ex() 返回 ok=False 的明细；调用方请检查非空。

用法：
    import sys; sys.path.insert(0, ".../工作文件/脚本")
    from qwen_worker import ask, ask_ex, health, wait_until_health

    text = ask("请把下面英文译成中文：\\n\\n...", max_tokens=900)
    r = ask_ex(prompt, max_tokens=900)   # {"ok","text","elapsed","attempts","finish_reason","usage","error"}

CLI：
    python3 qwen_worker.py --health
    python3 qwen_worker.py --wait-health 900
    python3 qwen_worker.py --ask "你好，请只回复 OK" --max-tokens 32
    python3 qwen_worker.py --selftest
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # .../工作文件
TEAM = ROOT / "团队"
LOG_PATH = Path(os.environ.get("QWEN_LOG", str(TEAM / "日志_qwen.md")))
BASE_URL = os.environ.get("QWEN_URL", "http://127.0.0.1:8770").rstrip("/")
CHAT_URL = BASE_URL + "/v1/chat/completions"
HEALTH_URL = BASE_URL + "/health"
MODEL = os.environ.get("QWEN_MODEL", "local")
LOCK_PATH = Path(os.environ.get("QWEN_LOCK", "/tmp/qwen_worker.lock"))

DEFAULT_TIMEOUT = 300.0
DEFAULT_RETRIES = 3
DEFAULT_MAX_TOKENS = 800
DEFAULT_RETRY_WAIT = 5.0

_thread_lock = threading.Lock()
STATS = {
    "calls": 0,          # ask_ex 调用次数
    "ok": 0,
    "fail": 0,
    "retries": 0,        # 额外重试次数（attempts-1 累计）
    "elapsed": 0.0,      # 全部调用墙钟耗时合计（秒）
    "prompt_tokens": 0,
    "completion_tokens": 0,
}
_last = {}

LOG_HEADER = (
    "# Qwen Worker 日志（唯一 writer：qwen-worker）\n\n"
    "- 模块：`工作文件/脚本/qwen_worker.py`\n"
    "- 端点：`http://127.0.0.1:8770/v1/chat/completions` · model=local · temperature=0 · enable_thinking=false · timeout=300s · 单并发 · 3 次重试\n"
    "- 格式：每次调用一行（时间 | ok/FAIL | 尝试次数 | 本次耗时 | prompt 字数 → max_tokens | tokens | 结果预览）\n\n"
    "## 调用流水\n\n"
)


def _ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _log_line(line: str) -> None:
    """向 日志_qwen.md 追加一行（带文件锁；失败不影响主流程）。"""
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                f.write(line.rstrip("\n") + "\n")
                f.flush()
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except Exception as e:  # pragma: no cover - 日志失败不应打断调用
        print("[qwen_worker] log write failed: %s" % e, file=sys.stderr)


def _ensure_log_header() -> None:
    try:
        if not LOG_PATH.exists() or LOG_PATH.stat().st_size == 0:
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(LOG_HEADER)
    except Exception as e:  # pragma: no cover
        print("[qwen_worker] log header failed: %s" % e, file=sys.stderr)


def health(timeout: float = 5.0) -> bool:
    """GET /health → True 表示服务在跑（DD 任务 10 分钟休息期间为 False，属正常）。"""
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
            return r.status == 200 and ("ok" in body or "status" in body)
    except Exception:
        return False


def wait_until_health(max_wait: float = 900.0, interval: float = 10.0, verbose: bool = True) -> bool:
    """等 Qwen 从 rest（健康检查 DOWN）恢复；最多等 max_wait 秒。"""
    t0 = time.time()
    while True:
        if health():
            return True
        waited = time.time() - t0
        if waited >= max_wait:
            return False
        if verbose:
            print("[qwen_worker] Qwen health DOWN; wait %.0fs (elapsed %.0fs)" % (interval, waited), flush=True)
        time.sleep(interval)


def _update_stats(ok: bool, attempts: int, elapsed: float, usage: dict) -> None:
    STATS["calls"] += 1
    STATS["ok" if ok else "fail"] += 1
    STATS["retries"] += max(0, attempts - 1)
    STATS["elapsed"] += elapsed
    STATS["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
    STATS["completion_tokens"] += int(usage.get("completion_tokens") or 0)


def ask_ex(
    prompt: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    temperature: float = 0.0,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    retry_wait: float = DEFAULT_RETRY_WAIT,
    extra_body: dict | None = None,
    log: bool = True,
    label: str = "",
) -> dict:
    """调用 Qwen，返回明细 dict：{ok, text, elapsed, attempts, finish_reason, usage, error}。

    * 串行：本次请求从发出到读完响应全程占锁（同进程线程锁 + 跨进程 flock）。
    * 失败（网络/HTTP/JSON/空文本）自动重试，最多 retries 次；重试等待 retry_wait * attempt 秒。
    * elapsed 为本次调用墙钟总耗时（含重试等待）；成功时同时写入 日志_qwen.md。
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")

    _ensure_log_header()
    t_start = time.time()
    attempts = 0
    last_err = ""
    text = ""
    finish_reason = ""
    usage: dict = {}
    ok = False

    base_body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": int(max_tokens),
        "temperature": temperature,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if extra_body:
        base_body.update(extra_body)
    payload = json.dumps(base_body, ensure_ascii=False).encode("utf-8")

    for attempt in range(1, int(retries) + 1):
        attempts = attempt
        t0 = time.time()
        try:
            with _thread_lock:
                LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
                with open(LOCK_PATH, "a+") as lf:
                    fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
                    try:
                        req = urllib.request.Request(
                            CHAT_URL,
                            data=payload,
                            headers={"Content-Type": "application/json"},
                        )
                        with urllib.request.urlopen(req, timeout=timeout) as r:
                            raw = r.read().decode("utf-8", "replace")
                    finally:
                        fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
            j = json.loads(raw)
            ch = (j.get("choices") or [{}])[0]
            msg = ch.get("message") or {}
            text = (msg.get("content") or "").strip()
            finish_reason = str(ch.get("finish_reason") or "")
            usage = j.get("usage") or {}
            if not text:
                raise ValueError("empty content (finish_reason=%s)" % finish_reason)
            ok = True
            last_err = ""
            break
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                detail = ""
            last_err = "HTTPError %s: %s %s" % (e.code, e.reason, detail)
            print("[qwen_worker] attempt %d/%d failed: %s" % (attempt, retries, last_err), file=sys.stderr, flush=True)
        except Exception as e:
            last_err = "%s: %s" % (type(e).__name__, e)
            print("[qwen_worker] attempt %d/%d failed: %s (%.1fs)" % (attempt, retries, last_err, time.time() - t0), file=sys.stderr, flush=True)
        if attempt < retries:
            time.sleep(float(retry_wait) * attempt)  # 5s, 10s ...（retry_wait=5）

    elapsed = time.time() - t_start
    _update_stats(ok, attempts, elapsed, usage)
    result = {
        "ok": ok,
        "text": text if ok else "",
        "elapsed": round(elapsed, 2),
        "attempts": attempts,
        "finish_reason": finish_reason,
        "usage": usage,
        "error": last_err,
    }
    _last.clear()
    _last.update(result)
    _last["prompt_chars"] = len(prompt)
    _last["max_tokens"] = int(max_tokens)
    _last["when"] = _ts()

    if log:
        tag = label or ""
        if ok:
            _log_line(
                "- %s | ok | try %d/%d | %.1fs | %s%d chars -> max %d | pt=%s ct=%s finish=%s | %r"
                % (
                    _ts(), attempts, retries, elapsed, (tag + " ") if tag else "",
                    len(prompt), int(max_tokens),
                    usage.get("prompt_tokens"), usage.get("completion_tokens"), finish_reason,
                    text[:60].replace("\n", " "),
                )
            )
        else:
            _log_line(
                "- %s | FAIL | try %d/%d | %.1fs | %s%d chars -> max %d | err=%s"
                % (_ts(), attempts, retries, elapsed, (tag + " ") if tag else "", len(prompt), int(max_tokens), last_err[:200])
            )
    return result


def ask(prompt: str, max_tokens: int = DEFAULT_MAX_TOKENS, **kwargs) -> str:
    """调用 Qwen 并返回文本（strip 后）。3 次重试、timeout 300；全部失败返回 ""。"""
    return ask_ex(prompt, max_tokens=max_tokens, **kwargs)["text"]


def last_call() -> dict:
    """最近一次 ask_ex 的明细（含 prompt_chars / max_tokens / when）。"""
    return dict(_last)


def stats() -> dict:
    """本进程累计统计。"""
    return dict(STATS)


# ---------------------------------------------------------------- CLI
def _main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="本地 Qwen 通用调用（单并发）")
    ap.add_argument("--health", action="store_true", help="检查 /health")
    ap.add_argument("--wait-health", type=float, default=None, metavar="SEC", help="等健康恢复最多 SEC 秒")
    ap.add_argument("--ask", default=None, help="直接提问的 prompt 文本")
    ap.add_argument("--file", default=None, help="从 UTF-8 文件读 prompt")
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    ap.add_argument("--selftest", action="store_true", help="最小自检（只回 OK）")
    a = ap.parse_args(argv)

    if a.health:
        print("health:", health())
        return 0 if health() else 1
    if a.wait_health is not None:
        ok = wait_until_health(a.wait_health)
        print("health:", ok)
        return 0 if ok else 1
    if a.selftest:
        prompt = "请只回复两个字：正常"
        r = ask_ex(prompt, max_tokens=32, label="selftest")
        print(json.dumps({k: v for k, v in r.items() if k != "text"}, ensure_ascii=False))
        print("text:", repr(r["text"]))
        return 0 if r["ok"] else 1
    if a.ask is not None or a.file is not None:
        prompt = a.ask if a.ask is not None else Path(a.file).read_text(encoding="utf-8")
        r = ask_ex(prompt, max_tokens=a.max_tokens, label="cli")
        print(r["text"] if r["ok"] else "ERR: " + r["error"], end="" if r["text"].endswith("\n") else "\n")
        print("[qwen_worker] ok=%s elapsed=%.1fs attempts=%d" % (r["ok"], r["elapsed"], r["attempts"]), file=sys.stderr)
        return 0 if r["ok"] else 1
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(_main())
