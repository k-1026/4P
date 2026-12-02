"""LLM API 호출 한 곳: 제미나이·GPT·클로드 중 설정한 것을 부른다 (표준 라이브러리만, SDK 없음).

환경 변수
  LLM_PROVIDER   gemini(기본) | openai | claude
  LLM_MODEL      모델 이름. gemini·claude는 안 적으면 기본값, openai는 꼭 적는다
  GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY   고른 회사의 키 (화면에는 절대 넣지 않는다)

대화는 회사와 상관없는 모양으로 주고받는다.
  {"role": "user", "text": "...", "images": [(mime, bytes)]}
  {"role": "assistant", "raw": 받은 그대로}            다음 호출에 그대로 돌려보낸다 (생각 서명 등을 잃지 않게)
  {"role": "tool", "results": [{"id", "name", "content": dict}]}
도구는 {"name", "description", "parameters": JSON Schema}.
"""
import base64
import json
import os
import urllib.request

NAMES = {"gemini": "제미나이", "openai": "GPT", "claude": "클로드"}
KEYS = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY"}
DEFAULTS = {"gemini": "gemini-3.5-flash-lite", "openai": "", "claude": "claude-opus-5-5"}


def provider():
    chosen = os.environ.get("LLM_PROVIDER", "").strip().lower()
    return chosen if chosen in KEYS else "gemini"


def model():
    name = os.environ.get("LLM_MODEL", "").strip()
    if not name and provider() == "gemini":
        name = os.environ.get("GEMINI_MODEL", "").strip()
    return name or DEFAULTS[provider()]


def key():
    value = os.environ.get(KEYS[provider()], "").strip()
    return value if value.isascii() else ""


def name():
    return NAMES[provider()]


def ready():
    return bool(key() and model())


def send(request, timeout=20):
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _post(url, payload, headers):
    return urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                  headers={"Content-Type": "application/json", **headers})


def _b64(raw):
    return base64.b64encode(raw).decode("ascii")


# ---------- 제미나이 ----------
def _gemini(system, messages, tools, max_tokens, as_json):
    contents = []
    for m in messages:
        if m["role"] == "user":
            parts = [{"text": m["text"]}]
            for i, (mime, raw) in enumerate(m.get("images") or []):
                parts += [{"text": f"이미지 {i}"}, {"inlineData": {"mimeType": mime, "data": _b64(raw)}}]
            contents.append({"role": "user", "parts": parts})
        elif m["role"] == "assistant":
            contents.append(m["raw"])
        else:
            contents.append({"role": "user", "parts": [
                {"functionResponse": {"name": r["name"], "response": r["content"],
                                      **({"id": r["id"]} if r.get("id") else {})}} for r in m["results"]]})
    config = {"maxOutputTokens": max_tokens}
    if as_json and not tools:
        config["responseMimeType"] = "application/json"
    payload = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": config}
    if tools:
        payload["tools"] = [{"functionDeclarations": [
            {k: v for k, v in t.items() if k != "parameters" or v.get("properties")} for t in tools]}]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model()}:generateContent"
    return _post(url, payload, {"x-goog-api-key": key()})   # 키는 주소가 아니라 헤더로


def _gemini_read(data):
    content = data["candidates"][0]["content"]
    parts = content.get("parts") or []
    calls = [{"id": p["functionCall"].get("id"), "name": p["functionCall"]["name"],
              "args": p["functionCall"].get("args") or {}} for p in parts if "functionCall" in p]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    return {"text": text, "calls": calls, "raw": {"role": "model", "parts": parts}}


# ---------- GPT ----------
def _openai(system, messages, tools, max_tokens, as_json):
    out = [{"role": "system", "content": system}]
    for m in messages:
        if m["role"] == "user":
            images = [{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{_b64(raw)}"}}
                      for mime, raw in m.get("images") or []]
            out.append({"role": "user", "content": [{"type": "text", "text": m["text"]}, *images] if images else m["text"]})
        elif m["role"] == "assistant":
            out.append(m["raw"])
        else:
            out += [{"role": "tool", "tool_call_id": r["id"], "content": json.dumps(r["content"], ensure_ascii=False)}
                    for r in m["results"]]
    payload = {"model": model(), "messages": out, "max_completion_tokens": max_tokens}
    if tools:
        payload["tools"] = [{"type": "function", "function": t} for t in tools]
    elif as_json:
        payload["response_format"] = {"type": "json_object"}
    return _post("https://api.openai.com/v1/chat/completions", payload, {"Authorization": f"Bearer {key()}"})


def _openai_read(data):
    message = data["choices"][0]["message"]
    calls = [{"id": c["id"], "name": c["function"]["name"], "args": json.loads(c["function"]["arguments"] or "{}")}
             for c in message.get("tool_calls") or []]
    return {"text": (message.get("content") or "").strip(), "calls": calls, "raw": message}


# ---------- 클로드 ----------
def _claude(system, messages, tools, max_tokens, as_json):
    out = []
    for m in messages:
        if m["role"] == "user":
            images = [{"type": "image", "source": {"type": "base64", "media_type": mime, "data": _b64(raw)}}
                      for mime, raw in m.get("images") or []]
            out.append({"role": "user", "content": [*images, {"type": "text", "text": m["text"]}]})
        elif m["role"] == "assistant":
            out.append({"role": "assistant", "content": m["raw"]})
        else:
            out.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": r["id"],
                 "content": json.dumps(r["content"], ensure_ascii=False)} for r in m["results"]]})
    payload = {"model": model(), "max_tokens": max(max_tokens, 4000), "system": system, "messages": out}
    headers = {"x-api-key": key(), "anthropic-version": "2023-06-01"}
    if tools:
        payload["tools"] = [{"name": t["name"], "description": t["description"],
                             "input_schema": t["parameters"]} for t in tools]
    if model() == "claude-opus-5-5":
        payload["output_config"] = {"effort": "low"}   # 짧은 답이라 생각을 적게
        payload["fallbacks"] = "default"               # 안전 분류기가 거절하면 서버가 다른 모델로 다시 시도
        headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
    return _post("https://api.anthropic.com/v1/messages", payload, headers)


def _claude_read(data):
    if data.get("stop_reason") == "refusal":
        raise ValueError("클로드가 답을 거절했어요")
    blocks = data["content"]
    calls = [{"id": b["id"], "name": b["name"], "args": b.get("input") or {}} for b in blocks if b["type"] == "tool_use"]
    text = "".join(b.get("text", "") for b in blocks if b["type"] == "text").strip()
    return {"text": text, "calls": calls, "raw": blocks}


_BUILD = {"gemini": (_gemini, _gemini_read), "openai": (_openai, _openai_read), "claude": (_claude, _claude_read)}


def chat(system, messages, tools=None, max_tokens=800, as_json=False, send=send):
    """한 번 호출 -> {"text", "calls": [{"id", "name", "args"}], "raw"}. 실패하면 예외(HTTPError, OSError, ValueError …)"""
    build, read = _BUILD[provider()]
    return read(send(build(system, messages, tools or [], max_tokens, as_json)))
