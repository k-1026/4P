"""에이전트 루프 직접 구현: LLM 호출 → 도구 실행 → 결과를 대화에 다시 넣기 → 반복.

SDK나 에이전트 프레임워크를 쓰지 않는다. 필요한 것은 llm.chat(API 호출) 하나다.
  - 지침: prompts/<파일>.md 를 읽어 시스템 프롬프트로 넣는다
  - 도구: 에이전트마다 코드에 정의한 목록만 실행한다. 목록에 없는 요청은 오류를 돌려준다
  - 대화: 에이전트마다 따로 만든 메시지 목록
  - 종료: 도구 요청이 없으면 끝. max_steps를 넘으면 실패
모든 호출·도구 실행·결과 주입은 trace에 남는다.
"""
import json
import os

import llm

PROMPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompts")


def instructions(file):
    with open(os.path.join(PROMPTS, file + ".md"), encoding="utf-8") as handle:
        return handle.read().strip()


def tool(name, description, run, **properties):
    """도구 하나. properties: 인자 이름=JSON Schema"""
    return {"spec": {"name": name, "description": description,
                     "parameters": {"type": "object", "properties": properties, "required": list(properties)}},
            "run": run}


def _execute(tools, call):
    found = next((t for t in tools if t["spec"]["name"] == call["name"]), None)
    if not found:
        return {"error": f"쓸 수 없는 도구예요: {call['name']}"}
    try:
        return {"result": found["run"](**call["args"])}
    except (TypeError, ValueError, KeyError) as error:
        return {"error": f"도구를 실행하지 못했어요: {type(error).__name__}"}


def run(agent, file, task, tools, trace, max_steps=4, send=llm.send):
    """에이전트 하나를 끝까지 돌리고 마지막 글을 돌려준다"""
    system = instructions(file)
    messages = [{"role": "user", "text": task}]          # 이 에이전트만의 대화
    for step in range(1, max_steps + 1):
        reply = llm.chat(system, messages, [t["spec"] for t in tools], send=send)
        trace.append({"agent": agent, "step": step, "type": "llm",
                      "calls": [c["name"] for c in reply["calls"]], "text": reply["text"][:300]})
        if not reply["calls"]:
            return reply["text"]
        messages.append({"role": "assistant", "raw": reply["raw"]})
        results = []
        for call in reply["calls"]:
            content = _execute(tools, call)
            trace.append({"agent": agent, "step": step, "type": "tool", "name": call["name"], "args": call["args"],
                          "ok": "error" not in content})
            results.append({"id": call["id"], "name": call["name"], "content": content})
        messages.append({"role": "tool", "results": results})
    raise ValueError(f"{agent}: {max_steps}번 안에 끝내지 못했어요")


def read_json(text):
    """에이전트의 마지막 글에서 JSON 객체만"""
    start, end = text.find("{"), text.rfind("}")
    data = json.loads(text[start:end + 1]) if start >= 0 else None
    if not isinstance(data, dict):
        raise ValueError("JSON 객체가 아니에요")
    return data
