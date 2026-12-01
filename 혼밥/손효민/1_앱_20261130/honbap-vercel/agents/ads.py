"""지도 광고: 광고 가게 목록과 목록 사이 배너. 누구나 읽고, 로그인한 관리자만 바꾼다 (auth.py).

data/ads.json 에 저장한다. PC 서버용이다.
Vercel은 파일을 저장할 수 없어 배포하려면 저장소(DB)를 따로 연결해야 한다.
"""
import json
import os
import re

import auth
import store

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "ads.json")
MAX_BANNERS, MAX_TEXT, MAX_LINK = 5, 40, 300
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
IMG = re.compile(r"^data:image/jpeg;base64,[A-Za-z0-9+/=]+$")
# 웹 화면에서 배너를 둘 수 있는 곳 (화면 /discover/의 data-slot 이름과 같다. list는 가게 webAfter곳 다음)
WEB_PLACES = ("home_top", "home_search", "home_filter", "list", "home_map", "home_hall", "home_how", "home_bottom",
              "diary_top", "diary_list", "diary_bottom", "my_top", "my_bottom", "foot")
WEB_SIZES = ("wide", "half", "small")
MAX_IMG = 40_000   # 화면이 152px로 줄여 보낸 배너 이미지


def _img(value):
    value = str(value or "")
    return value if len(value) <= MAX_IMG and IMG.match(value) else ""


def _banners(value):
    """문구가 있는 배너만. 링크는 https 주소만 남긴다"""
    out = []
    for b in value if isinstance(value, list) else []:
        if not isinstance(b, dict):
            continue
        text, link = str(b.get("text") or "").strip()[:MAX_TEXT], str(b.get("link") or "").strip()[:MAX_LINK]
        if text:
            after = b.get("webAfter")
            after = after if isinstance(after, int) and not isinstance(after, bool) and 1 <= after <= 100 else 4
            color = lambda key: str(b.get(key) or "") if HEX.match(str(b.get(key) or "")) else ""
            out.append({"text": text, "link": link if link.startswith("https://") else "",
                        "sub": str(b.get("sub") or "").strip()[:30], "emoji": str(b.get("emoji") or "").strip()[:4],
                        "bg": color("bg"), "fg": color("fg"), "img": _img(b.get("img")),
                        "app": b.get("app") is not False, "web": b.get("web") if b.get("web") in WEB_PLACES else "",
                        "webAfter": after, "webSize": b.get("webSize") if b.get("webSize") in WEB_SIZES else "wide"})
    return out[:MAX_BANNERS]


def load(path=PATH):
    """{"ads": [가게 번호], "banners": [{"text", "link"}]}"""
    try:
        if store.cloud() and path == PATH:
            data = store.get("ads") or {}
        else:
            with open(path, encoding="utf-8") as file:
                data = json.load(file)
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    return {"ads": [i for i in data.get("ads") or [] if isinstance(i, int)], "banners": _banners(data.get("banners"))}


def read(path=PATH):
    return {"ok": True, **load(path)}


def handle(body, path=PATH):
    """{"token", "id"?, "on"?, "banners"?} -> 관리자 확인 뒤 바꾼다"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 바꿀 수 있어요. 다시 로그인해 주세요."}
    data, shop = load(path), body.get("id")
    if isinstance(shop, int) and not isinstance(shop, bool):
        data["ads"] = [i for i in data["ads"] if i != shop] + ([shop] if body.get("on") is True else [])
    if "banners" in body:
        data["banners"] = _banners(body["banners"])
    if store.cloud() and path == PATH:
        store.put("ads", data)
    else:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False)
    return {"ok": True, **data}
