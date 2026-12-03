import json, re, sys, csv, datetime
sys.stdout.reconfigure(encoding="utf-8")
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

T = r"C:\Users\Green\.aside\u\0\sessions\2026-11-19_WxOQKk7ly49OsuuP\tmp"
A = r"C:\Users\Green\.aside\u\0\sessions\2026-11-19_WxOQKk7ly49OsuuP\artifacts"
nvC = json.load(open(T + r"\x2_nv_cand.json", encoding="utf-8"))
nvR = json.load(open(T + r"\x2_nv_res.json", encoding="utf-8"))
kkC = json.load(open(T + r"\x2_kk_cand.json", encoding="utf-8"))
kkR = json.load(open(T + r"\x2_kk_res.json", encoding="utf-8"))
TODAY = datetime.date.today().isoformat()
GUS = ["중구", "동구", "서구", "남구", "북구", "수성구", "달서구", "달성군", "군위군"]

EXC_AFTER = re.compile(r"추천|권장|석|좌석|테이블|룸|까지|하면|시키면|이면|가서|와서|가면|오면|먹기|모임|방문하|부터\s*\d+인|단체")
SIDE = re.compile(r"볶음밥|사리|공기밥|공깃밥|추가|라면|음료|주류|소주|맥주|포장|배달|도시락")
WHOLE = re.compile(r"전\s*메뉴|모든\s*메뉴|첫\s*주문|기본\s*[2-4]\s*인분|최소\s*주문")
TIME = re.compile(r"점심|런치|평일|특선|저녁\s*만|주말")


def ok_hit(h, is_menu=False):
    ctx = h["ctx"]; hit = h["hit"]
    i = ctx.find(hit)
    after = ctx[i + len(hit): i + len(hit) + 16] if i >= 0 else ""
    if EXC_AFTER.search(after):
        return False
    if is_menu and SIDE.search(h.get("item") or ""):
        return False
    before = ctx[max(0, i - 20): i] if i >= 0 else ""
    if not is_menu and re.search(r"볶음밥|보끔밥|솥\s*밥|공기밥|사리|추가\s*주문|추가는", before):
        return False
    return True


def norm(s):
    s = re.sub(r"[\s\(\)\[\]·・&,.\-_/]", "", s or "")
    return s


def roadkey(s):
    m = re.search(r"(\S+(?:로|길)\S*)\s*(\d+(?:-\d+)?)", s or "")
    return (m.group(1) + " " + m.group(2)) if m else ""


def nv_date(d):
    if not d:
        return ""
    p = d.split(".")
    try:
        if len(p) >= 4 and len(p[0]) == 2 and p[2] and p[2].isdigit() and int(p[0]) > 12:
            return f"20{p[0]}-{int(p[1]):02d}-{int(p[2]):02d}"
        mo, dd = int(p[0]), int(p[1])
        return f"2026-{mo:02d}-{dd:02d}"
    except Exception:
        return d


# ---- index naver
nv_by_name, nv_by_road = {}, {}
for id_, c in nvC.items():
    r = nvR.get(id_) or {}
    road = r.get("road") or c.get("road") or ""
    nv_by_name.setdefault((c["gu"], norm(c["name"])), id_)
    rk = roadkey(road)
    if rk:
        nv_by_road.setdefault((c["gu"], rk), []).append(id_)


def ev_from_nv(id_):
    r = nvR.get(id_) or {}
    ev = []
    for h in r.get("menuHits") or []:
        if ok_hit(h, True):
            ev.append(dict(kind="메뉴표기", src="네이버 플레이스 메뉴", text=f'{h.get("item")} {("(" + h["price"] + ")") if h.get("price") else ""} … {h["ctx"]}'.strip(), url=f"https://map.naver.com/p/entry/place/{id_}", date="", solo=h["solo"], item=h.get("item"), rank=1))
    for h in r.get("replyHits") or []:
        if ok_hit(h):
            ev.append(dict(kind="사장답글", src="네이버 플레이스 리뷰 답글", text=h["ctx"], url=f"https://pcmap.place.naver.com/restaurant/{id_}/review/visitor", date=nv_date(h.get("date")), solo=h["solo"], item=None, rank=2))
    for h in r.get("revHits") or []:
        if ok_hit(h):
            ev.append(dict(kind="방문자리뷰", src="네이버 플레이스 방문자 리뷰", text=h["ctx"], url=f"https://pcmap.place.naver.com/restaurant/{id_}/review/visitor", date=nv_date(h.get("date")), solo=h["solo"], item=None, rank=3))
    return ev


def ev_from_kk(id_):
    r = kkR.get(id_) or {}
    ev = []
    for h in r.get("menuHits") or []:
        if ok_hit(h, True):
            ev.append(dict(kind="메뉴표기", src="카카오맵 메뉴", text=f'{h.get("item")} ({h.get("price")}원)' if h.get("price") else h.get("item"), url=f"https://place.map.kakao.com/{id_}", date="", solo=h["solo"], item=h.get("item"), rank=1))
    for h in r.get("revHits") or []:
        if ok_hit(h):
            ev.append(dict(kind="방문자리뷰", src="카카오맵 후기", text=h["ctx"], url=f"https://place.map.kakao.com/{id_}", date=h.get("date", ""), solo=h["solo"], item=None, rank=3))
    for h in r.get("blogHits") or []:
        if ok_hit(h):
            ev.append(dict(kind="블로그", src="카카오맵 블로그 리뷰(네이버 블로그 등)", text=h["ctx"], url=h.get("url") or f"https://place.map.kakao.com/{id_}", date=h.get("date", ""), solo=h["solo"], item=None, rank=4))
    return ev


# ---- build entities
ents = {}
for id_ in nvC:
    ev = ev_from_nv(id_)
    if ev:
        ents["N" + id_] = dict(nv=id_, kk=None, ev=ev)
matched_kk = set()
for kid, c in kkC.items():
    ev = ev_from_kk(kid)
    nid = nv_by_name.get((c["gu"], norm(c["name"])))
    if not nid:
        rk = roadkey(c.get("road"))
        cands = nv_by_road.get((c["gu"], rk), []) if rk else []
        for x in cands:
            a, b = norm(nvC[x]["name"]), norm(c["name"])
            if a[:3] == b[:3] or a in b or b in a:
                nid = x; break
    if nid and ("N" + nid) in ents:
        ents["N" + nid]["kk"] = kid; ents["N" + nid]["ev"] += ev; matched_kk.add(kid)
    elif ev:
        key = ("N" + nid) if nid else ("K" + kid)
        ents[key] = dict(nv=nid, kk=kid, ev=ev)

rows = []
stat = {g: dict(total=0, 확정=0, 추정=0, 불가only=0, nv=0, kk=0, both=0) for g in GUS}
for key, e in ents.items():
    nid, kid = e["nv"], e["kk"]
    nc = nvC.get(nid) if nid else None
    nr = nvR.get(nid) or {} if nid else {}
    kc = kkC.get(kid) if kid else None
    kr = kkR.get(kid) or {} if kid else {}
    name = (nc or kc)["name"]; gu = (nc or kc)["gu"]
    dong = (nc or {}).get("dong") or (kc or {}).get("dong", "")
    road = nr.get("road") or (nc or {}).get("road") or kr.get("road") or (kc or {}).get("road", "")
    cat = nr.get("cat") or (nc or {}).get("cat") or (kc or {}).get("cat", "")
    repr_ = nr.get("repr") or kr.get("repr") or ""
    ev = sorted(e["ev"], key=lambda x: (x["rank"], 0 if "네이버" in x["src"] else 1))
    min_ev = [x for x in ev if not x["solo"]]
    solo_ev = [x for x in ev if x["solo"]]
    if any(x["kind"] in ("메뉴표기", "사장답글") for x in min_ev):
        verdict = "2인분이상_확정"
    elif min_ev:
        verdict = "2인분이상_추정"
    else:
        verdict = "미상"
    alone, wp = nr.get("alone"), nr.get("withPeople")
    if solo_ev:
        solo = "불가"
    elif alone:
        solo = "가능"
    else:
        solo = "미상"
    alltext = " ".join(x["text"] for x in ev)
    timec = ""
    if any(TIME.search(x["text"]) for x in min_ev):
        t = next(x["text"] for x in min_ev if TIME.search(x["text"]))
        timec = "점심특선 등 특정 시간대 메뉴에 조건 (" + t[:40] + ")"
    if WHOLE.search(" ".join(x["text"] for x in min_ev)):
        scope = "가게 전체"
    elif any(x["kind"] == "메뉴표기" for x in min_ev):
        scope = "일부 메뉴"
    else:
        scope = ""
    e1 = (min_ev or solo_ev)[0]
    rest = [x for x in ev if x is not e1]
    e2 = next((x for x in rest if x["src"].split()[0] != e1["src"].split()[0]), rest[0] if rest else None)
    plat = "네이버+카카오" if (nid and kid) else ("네이버" if nid else "카카오")
    hit_items = sorted({x["item"] for x in min_ev if x.get("item")})
    note = [f"플랫폼: {plat}", f"플랫폼 카테고리: {cat}"]
    if hit_items:
        note.append("조건 메뉴: " + ", ".join(hit_items[:5]))
    if solo == "가능":
        note.append("1인입장 '가능'은 최근 리뷰의 '혼자' 태그 근거(2인분 주문 여부는 모름)")
    if len(min_ev) > 2:
        note.append(f"근거 총 {len(min_ev)}건")
    rows.append(dict(gu=gu, name=name, dong=dong, road=road, repr=repr_, verdict=verdict, solo=solo, timec=timec, scope=scope,
                     e1=e1, e2=e2, alone=alone if nid else "", wp=wp if nid else "", note="; ".join(note), plat=plat))
    s = stat[gu]; s["total"] += 1
    if verdict == "2인분이상_확정": s["확정"] += 1
    elif verdict == "2인분이상_추정": s["추정"] += 1
    else: s["불가only"] += 1
    s["nv" if plat == "네이버" else ("kk" if plat == "카카오" else "both")] += 1

order = {"2인분이상_확정": 0, "2인분이상_추정": 1, "미상": 2}
rows.sort(key=lambda r: (GUS.index(r["gu"]), order[r["verdict"]], r["name"]))

HDR = "수집ID,표본구분(기본/예비),관리번호(인허가),상호,구군,행정동,도로명주소,인허가_업태,상권_업종소분류,대표메뉴,최소주문_판정(2인분이상_확정/2인분이상_추정/1인분가능_확정/미상),1인입장_판정(불가/가능/미상),시간대제한(예: 점심 피크만),조건_적용범위(가게 전체/일부 메뉴),근거1_종류(메뉴표기/사장답글/방문자리뷰/블로그/커뮤니티/공공DB),근거1_출처(플랫폼),근거1_원문,근거1_URL,근거1_작성일,근거2_종류,근거2_출처,근거2_원문,근거2_URL,근거2_작성일,혼자_태그_리뷰수,동행태그_전체_리뷰수,확인일,확인자,비고".split(",")
cnt = {g: 0 for g in GUS}
out_rows = []
for r in rows:
    cnt[r["gu"]] += 1
    e1, e2 = r["e1"], r["e2"]
    out_rows.append([f'DG-{r["gu"]}-{cnt[r["gu"]]:03d}', "기본", "", r["name"], r["gu"], r["dong"], r["road"], "", "", r["repr"], r["verdict"], r["solo"], r["timec"], r["scope"],
                     e1["kind"], e1["src"], e1["text"][:300], e1["url"], e1["date"],
                     e2["kind"] if e2 else "", e2["src"] if e2 else "", (e2["text"][:300] if e2 else ""), e2["url"] if e2 else "", e2["date"] if e2 else "",
                     r["alone"], r["wp"], TODAY, "Aside(자동수집)", r["note"]])

def _cl(v):
    return re.sub(r'[\ud800-\udfff]', '', v) if isinstance(v, str) else v
out_rows = [[_cl(v) for v in row] for row in out_rows]
# CSV (same format)
with open(A + r"\대구_2인분이상_식당_네이버카카오_구군별.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(HDR); w.writerows(out_rows)

# XLSX
F = "맑은 고딕"; thin = Side(style="thin", color="BFBFBF"); B = Border(left=thin, right=thin, top=thin, bottom=thin)
H = PatternFill("solid", fgColor="DDEBF7")
wb = Workbook(); ws = wb.active; ws.title = "요약"
ws["A1"] = f"대구 2인분 이상 주문 조건 식당 (네이버맵·카카오맵, 확인일 {TODAY})"; ws["A1"].font = Font(name=F, size=12, bold=True)
sh = ["구군", "전체", "2인분이상_확정", "2인분이상_추정", "1인 손님 불가만 확인(최소주문 미상)", "네이버에서만 검색됨", "카카오에서만 검색됨", "두 플랫폼 모두 검색됨"]
for j, h in enumerate(sh, 1):
    c = ws.cell(3, j, h); c.font = Font(name=F, bold=True); c.fill = H; c.border = B; c.alignment = Alignment(wrap_text=True, horizontal="center")
tot = [0] * 7
for i, g in enumerate(GUS, 4):
    s = stat[g]; vals = [s["total"], s["확정"], s["추정"], s["불가only"], s["nv"], s["kk"], s["both"]]
    tot = [a + b for a, b in zip(tot, vals)]
    for j, v in enumerate([g] + vals, 1):
        c = ws.cell(i, j, v); c.font = Font(name=F); c.border = B
r0 = 4 + len(GUS)
for j, v in enumerate(["합계"] + tot, 1):
    c = ws.cell(r0, j, v); c.font = Font(name=F, bold=True); c.border = B
notes = [
    "수집 방법",
    f"- 후보: 9개 구군 × 34개 업종 키워드(막창·곱창·닭갈비·찜·전골·찌개·백반 등 2인분 판매가 흔한 업종)로 네이버(검색당 최대 70곳)와 카카오(검색당 최대 75곳) 검색 → 네이버 {len(nvC):,}곳, 카카오 {len(kkC):,}곳.",
    "- 각 가게에서 확인한 것: 네이버 메뉴 전체 + 최근 방문자 리뷰 약 20건 + 사장 답글 / 카카오 메뉴 전체 + 첫 화면 후기 3건 + 블로그 리뷰 요약.",
    "- 검출 문구: 'N인분 이상/부터', 'N인 이상', '최소 N인'(N=2~4), '1인분 불가/안 됨', '혼자·1인 손님 안 받음'. '주문 시 서비스', '예약', '배달·포장', '추천', 좌석 수, 볶음밥·사리 같은 추가 메뉴는 제외.",
    "판정 기준",
    "- 2인분이상_확정: 가게가 직접 적은 근거(메뉴 표기, 사장 답글)가 있음.",
    "- 2인분이상_추정: 방문자 리뷰나 블로그에만 나옴(손님 경험담).",
    "- 미상(1인입장 불가): '1인 손님 안 받음'만 확인되고 최소 주문량은 모름.",
    "- 1인입장 '가능': 최근 리뷰에 '혼자' 태그가 있다는 뜻(2인분을 시켰는지는 모름). '불가'는 리뷰·답글에 1인 손님 거절이 적힌 경우.",
    "- 조건_적용범위: 메뉴 표기는 '일부 메뉴'(해당 메뉴에만 조건), '첫 주문/전 메뉴/기본 N인분'이 있으면 '가게 전체'. 리뷰만 있으면 비워둠.",
    "한계",
    "- 표기가 없다고 1인분이 된다는 뜻이 아님. 실제 조건 표기가 없는 가게가 대부분이라 이 목록은 '확인된 곳'만 담은 최소치.",
    "- 관리번호(인허가)·인허가_업태·상권_업종소분류는 매칭하지 않아 비워둠. 행정동 칸은 플랫폼 주소의 법정동(예: 월성동) 기준.",
    "- 혼자_태그_리뷰수/동행태그_전체_리뷰수는 네이버 최근 리뷰 약 20건 기준(카카오만 있는 가게는 공란).",
    "- 메뉴 표기는 작성일이 없어 근거 작성일 공란. 리뷰 날짜는 네이버 표기(연도 없는 'M.D')를 2026년으로 환산.",
]
for i, n in enumerate(notes, r0 + 2):
    c = ws.cell(i, 1, n); c.font = Font(name=F, size=10, bold=n in ("수집 방법", "판정 기준", "한계"))
for j, wdt in enumerate([10, 8, 14, 14, 18, 10, 10, 12], 1):
    ws.column_dimensions[get_column_letter(j)].width = wdt

widths = [14, 8, 10, 26, 8, 10, 32, 10, 10, 20, 16, 10, 22, 12, 10, 18, 60, 36, 11, 10, 18, 50, 36, 11, 8, 10, 11, 14, 50]
def write_sheet(name, data):
    w = wb.create_sheet(name)
    for j, h in enumerate(HDR, 1):
        c = w.cell(1, j, h); c.font = Font(name=F, bold=True, size=9); c.fill = H; c.border = B; c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, row in enumerate(data, 2):
        for j, v in enumerate(row, 1):
            c = w.cell(i, j, v); c.font = Font(name=F, size=9); c.alignment = Alignment(wrap_text=False, vertical="top")
    for j, wdt in enumerate(widths, 1):
        w.column_dimensions[get_column_letter(j)].width = wdt
    w.freeze_panes = "E2"; w.auto_filter.ref = w.dimensions
for g in GUS:
    write_sheet(g, [r for r in out_rows if r[4] == g])
write_sheet("전체", out_rows)
wb.save(A + r"\대구_2인분이상_식당_네이버카카오_구군별.xlsx")
print("rows", len(out_rows)); print(json.dumps(stat, ensure_ascii=False))
for r in out_rows[:5]: print(r[3], r[4], r[10], r[11], r[14], r[16][:80])
