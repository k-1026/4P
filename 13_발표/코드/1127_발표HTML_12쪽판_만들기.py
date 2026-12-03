# 4차안 11쪽 발표 HTML 만들기: 11-27판(28쪽)에서 틀(CSS·스크립트)과 부록 쪽을 가져온다.
import re, sys
SRC, OUT = sys.argv[1], sys.argv[2]
html = open(SRC, encoding="utf-8").read()

head = html[: html.index("</style>")]
tail = html[html.index("<script>"):]

# 쪽 나누기: <div class="frame"> ... </div> 단위, section id로 찾기
frames = re.findall(r'<div class="frame">\n(.*?)\n</div>\n(?=<div class="frame">|</div>\n<script>)', html, re.S)
by_id = {}
for f in frames:
    m = re.search(r'<section id="([^"]+)"', f)
    if m:
        by_id[m.group(1)] = f

CSS = """
/* ===== 4차안 (2026-12-02): 만든 것을 층층이 ===== */
.lay { padding-bottom: 250px; }
.foot { position: absolute; left: 76px; top: 836px; width: 1767px; display: flex; flex-direction: column; gap: 10px; }
.m .files { font-size: 21px; line-height: 30px; color: #5B6878; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.files b { color: #123C69; margin-right: 10px; }
.who2 { display: flex; gap: 16px; }
.m .who2 p { flex: 1; font-size: 26px; line-height: 36px; padding: 10px 22px; border-radius: 10px; background: #EDF2F7; color: #1C2733; }
.who2 b { color: #123C69; margin-right: 10px; }
.m .who2 p.us { background: #FDF3CF; }
.who2 .us b { color: #7A5C00; }
/* 4단계 계단 */
.stair { width: 1690px; display: flex; align-items: flex-end; gap: 18px; }
.stp { flex: 1; box-sizing: border-box; background: #EDF2F7; border-radius: 14px 14px 0 0; border-top: 10px solid #9EB4CC; padding: 16px 24px; display: flex; flex-direction: column; gap: 4px; }
.m .stp h3 { font-size: 38px; line-height: 52px; color: #123C69; font-weight: 700; }
.m .stp p { font-size: 26px; line-height: 36px; color: #1C2733; }
.stp .pg2 { font-size: 22px; color: #5B6878; font-weight: 700; }
.stp.on { background: #123C69; border-top-color: #B4542F; }
.m .stp.on h3, .m .stp.on p, .stp.on .pg2 { color: #FFFFFF; }
.h1s { height: 185px; } .h2s { height: 220px; } .h3s { height: 255px; } .h4s { height: 290px; }
/* 기획 한 장: 다섯 칸 흐름 */
.flow5 { width: 1690px; display: flex; align-items: stretch; gap: 10px; }
.fc { flex: 1; background: #EDF2F7; border-radius: 14px; border-top: 10px solid #123C69; padding: 18px 18px 20px; display: flex; flex-direction: column; gap: 6px; }
.m .fc h3 { font-size: 30px; line-height: 42px; color: #123C69; font-weight: 700; }
.m .fc p { font-size: 25px; line-height: 35px; color: #1C2733; }
.fc.hot { background: #123C69; border-top-color: #B4542F; }
.m .fc.hot h3, .m .fc.hot p { color: #FFFFFF; }
.m .fc .big2 { font-size: 46px; line-height: 56px; font-weight: 700; color: #B4542F; }
.m .farr2 { flex: none; align-self: center; font-size: 40px; font-weight: 700; color: #9AA6B2; }
/* 표지 첫 30초 */
.hook { margin-top: 36px; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.hook .hn { font-size: 120px; line-height: 140px; font-weight: 700; color: #123C69; }
.hook .hn small { font-size: 56px; color: #5B6878; }
.hook .hc { font-size: 36px; line-height: 52px; color: #1C2733; text-align: center; }
.hook .hc b { color: #B4542F; }
.cover .team2 { font-size: 26px; font-weight: 700; color: #FFFFFF; background: #123C69; line-height: 60px; padding: 0 42px; border-radius: 30px; margin-top: 26px; }
/* 3층: 에이전트 구조를 줄여 넣음 */
.lay .stack { gap: 16px; }
.lay .agents.arw { display: none; }
.lay .orch { min-height: 0; padding: 16px 40px; }
.m.lay .orch .desc { font-size: 30px; line-height: 42px; }
.m.lay .agent { min-height: 0; padding: 18px 14px 22px; }
.lay .datarow { margin-top: 0; padding: 12px 28px; }
.lay .dchip { padding: 10px 20px; }
/* 5차안: 12쪽 */
.flow5.tall .fc { padding: 24px 20px 22px; gap: 8px; min-height: 430px; box-sizing: border-box; }
.m .fc .lab2 { margin-top: auto; font-size: 21px; line-height: 30px; color: #5B6878; font-weight: 700; }
.fc b { color: #B4542F; }
.why3 .qn { padding: 34px 24px 32px; gap: 12px; min-height: 420px; box-sizing: border-box; justify-content: center; }
.m .why3 .k3 { font-size: 32px; line-height: 44px; font-weight: 700; color: #B4542F; }
.m .why3 .qn .c { font-size: 29px; line-height: 42px; }
.f4 .fnum { font-size: 78px; line-height: 110px; }
.f4 .farr { font-size: 44px; }
.m .f4 .fcap { font-size: 27px; line-height: 40px; }
.m .chg { width: 100%; font-size: 27px; line-height: 38px; }
.m .chg td, .m .chg th { padding: 9px 16px; }
.m .panel .line b { margin-right: 10px; }
/* 서비스 쪽 */
.svc { flex: 1; background: #EDF2F7; border-radius: 14px; border-top: 12px solid #123C69; padding: 26px 30px; display: flex; flex-direction: column; gap: 6px; box-sizing: border-box; }
.m .svc h3 { font-size: 40px; line-height: 56px; color: #123C69; font-weight: 700; }
.m .svc .own { font-size: 26px; line-height: 36px; color: #B4542F; font-weight: 700; }
.m .svc .line { font-size: 30px; line-height: 44px; }
.m .svc .u { font-size: 22px; line-height: 32px; color: #5B6878; margin-top: auto; padding-top: 10px; border-top: 2px solid #CFD8E3; }
.base { width: 1690px; margin-top: 22px; background: #123C69; color: #FFFFFF; border-radius: 14px; font-size: 32px; line-height: 46px; padding: 18px 30px; box-sizing: border-box; text-align: center; font-weight: 700; }
/* 라이브 */
.live { flex: 1; background: #EDF2F7; border-radius: 14px; border-top: 12px solid #123C69; padding: 24px 28px; display: flex; flex-direction: column; gap: 8px; box-sizing: border-box; }
.live .ln1 { display: flex; justify-content: space-between; align-items: baseline; }
.m .live h3 { font-size: 40px; line-height: 56px; color: #123C69; font-weight: 700; }
.live .ltm { font-size: 34px; font-weight: 700; color: #B4542F; }
.m .live .lay2 { font-size: 24px; line-height: 34px; color: #5B6878; font-weight: 700; }
.m .live ol { font-size: 30px; line-height: 46px; padding-left: 36px; }
.m .live .u { font-size: 22px; line-height: 32px; margin-top: auto; padding-top: 10px; border-top: 2px solid #CFD8E3; }
.live .u a { color: #123C69; font-weight: 700; text-decoration: none; }
.m .backup { margin-top: 22px; font-size: 30px; line-height: 44px; color: #7A5C00; background: #FDF3CF; border-radius: 12px; padding: 14px 28px; text-align: center; }
/* 품질 쪽 */
.qnum { width: 1690px; display: flex; gap: 20px; }
.qn { flex: 1; background: #EDF2F7; border-radius: 14px; border-top: 12px solid #123C69; padding: 18px 24px 20px; display: flex; flex-direction: column; align-items: center; }
.qn .v { font-size: 76px; line-height: 92px; font-weight: 700; color: #123C69; white-space: nowrap; }
.m .qn .c { font-size: 27px; line-height: 38px; text-align: center; color: #1C2733; }
.qn .lab { font-size: 20px; line-height: 28px; color: #5B6878; font-weight: 700; margin-top: 4px; }
.qrow { width: 1690px; display: flex; gap: 20px; margin-top: 20px; }
.m .qrow .panel { padding: 22px 30px 24px; }
.m .qrow .panel h3 { font-size: 36px; line-height: 50px; }
.m .qrow .panel ul { font-size: 27px; line-height: 40px; padding-left: 30px; }
/* 매핑표 · 마지막 쪽 */
.m .map4 { width: 1690px; font-size: 25px; line-height: 34px; }
.m .map4 td, .m .map4 th { padding: 10px 14px; }
.m .map4 .head th { background: #123C69; color: #FFFFFF; }
.m .map4 .s { font-weight: 700; color: #123C69; white-space: nowrap; }
.m .map4 .p { font-size: 20px; line-height: 28px; color: #5B6878; }
.m .map4 .ok { color: #1F7A5C; font-weight: 700; }
.m .map4 .wip { color: #B4542F; font-weight: 700; }
.last { width: 1690px; display: flex; gap: 20px; }
.m .last .panel { padding: 24px 28px; }
.m .last .panel h3 { font-size: 36px; line-height: 50px; }
.m .last .panel ol, .m .last .panel ul { font-size: 27px; line-height: 40px; padding-left: 32px; }
.m .last .panel .line { font-size: 27px; line-height: 40px; }
.urls { width: 1690px; display: flex; gap: 14px; margin-top: 20px; }
.m .urls p { flex: 1; text-align: center; background: #123C69; color: #FFFFFF; border-radius: 12px; font-size: 24px; line-height: 34px; padding: 12px 10px; font-weight: 700; }
.urls a { color: #FFFFFF; text-decoration: none; }
"""

STEPS = ["리서치", "기획", "생성제작", "자동화발표"]
def crumbs(on):
    parts = []
    for s in STEPS:
        parts.append(f'<p class="step{" on" if s in on else ""}">{s}</p>')
    return '<div class="crumbs"><div class="ln"></div>' + '<p class="sep">›</p>'.join(parts) + '<div class="ln"></div></div>'

def page(pid, n, tag, on, title, body, aside, sub=None, cls="m", foot=None):
    s = [f'<!-- ===== {n}쪽 · {pid} ===== -->', f'<section id="{pid}" class="{cls}">', '<div class="bar"></div>',
         '<p class="brand">혼밥 · 팀 4P</p>', f'<p class="tag">{tag}</p>', '<div class="rule"></div>', crumbs(on),
         f'<h1 class="title hero">{title}</h1>']
    if sub: s.append(f'<p class="sub">{sub}</p>')
    s.append(body)
    if foot:
        files, ai, us = foot
        s.append(f'<div class="foot"><p class="files"><b>파일</b>{files}</p><div class="who2"><p class="ai"><b>AI가 한 일</b>{ai}</p><p class="us"><b>우리가 한 일</b>{us}</p></div></div>')
    s.append(f'<p class="pgn">{n}</p>')
    s.append(f'<aside>{aside}</aside>')
    s.append('</section>')
    return "\n".join(s)

P = []

# 1 표지 + 첫 30초
P.append("""<!-- ===== 1쪽 · cover ===== -->
<section id="cover" class="cover">
<div class="bar"></div>
<h1 class="logo">혼밥</h1>
<p class="lead">1인분 되는 집만 골라 주는 혼밥 추천 AI 에이전트</p>
<div class="hook">
<p class="hn">391곳 <small>/ 1,134곳</small></p>
<p class="hc">동성로 식당 중 혼자 가서 1인분을 먹을 수 있다고 확인된 곳은 <b>34%</b><br>맛집 앱 4곳은 모두 1인분으로 거를 수 없다</p>
</div>
<p class="team2">팀 4P · 2026-12-04 데모데이</p>
<p class="pgn">1</p>
<aside>첫 30초: "동성로 식당 1,134곳을 전부 확인했더니, 혼자 가서 1인분을 먹을 수 있는 곳은 391곳, 34%였습니다. 그런데 맛집 앱 4곳 중 1인분으로 거를 수 있는 앱은 하나도 없었습니다."

[실측] 1_앱/db/넘겨주기_혼밥DB.md (1,134곳 중 1인분 메뉴 + 네이버 지도 '혼밥하기 좋아요' 5명 이상, 같은 가게는 합침)
[직접 확인] 맛집 앱 4곳: 네이버 지도 · 카카오맵(웹) · 다이닝코드 · 캐치테이블
나머지 743곳이 모두 혼밥이 안 되는 곳은 아님(후기 5명 미만 포함).</aside>
</section>""")

# 2 누구의 문제인가 (자료 · 페르소나 · 페인포인트 · 여정지도)
P.append(page("who", 2, "문제", ["리서치", "기획"], "누구의 문제인가",
"""<div class="col"><div class="flow5 tall">
<div class="fc"><h3>자료</h3><p class="big2">285건</p><p>대구 고객 글</p><p>+ 공개 통계 4개</p><p>+ 맛집 앱 4곳 비교</p></div>
<p class="farr2">→</p>
<div class="fc"><h3>페르소나</h3><p class="big2">32세</p><p>직장인 1인가구</p><p>평일 점심을 혼자</p><p class="lab2">25~39세 1인가구 29.1%가 평일 점심 혼자 [공개]</p></div>
<p class="farr2">→</p>
<div class="fc"><h3>페인포인트</h3><p class="big2">0곳</p><p>1인분으로 거를 수 있는 맛집 앱</p><p class="lab2">4곳 모두 필터 없음 [직접 확인]</p></div>
<p class="farr2">→</p>
<div class="fc"><h3>고객여정지도</h3><p class="big2">−2</p><p>가장 막히는 곳</p><p><b>근처 식당 찾기</b></p><p class="lab2">고객 글 285건으로 그림</p></div>
<p class="farr2">→</p>
<div class="fc hot"><h3>그래서</h3><p class="big2" style="font-size:36px;line-height:56px;white-space:nowrap">1인분 × 가격</p><p>두 가지로 걸러서</p><p>3곳을 추천</p></div>
</div></div>""",
"""압축해서 40초: "고객 글 285건과 공개 통계에서 시작했습니다. 평일 점심을 혼자 먹는 32세 직장인을 페르소나로 세웠고, 이분이 가장 막히는 곳은 '근처 식당 찾기'였습니다. 그런데 맛집 앱 중 1인분으로 거를 수 있는 앱은 하나도 없었습니다. 그래서 1인분과 한 끼 가격으로 걸러 3곳을 추천하는 서비스를 만들었습니다."

페르소나는 '확정'이 아니라 '고객 글로 세운 페르소나'라고 말한다.
[공개] 29.1%: 생활시간조사 2024 (MDIS), 25~39세 1인가구 평일 점심 혼자 (전국)
출처: 00_페르소나_문서/혼밥페르소나_최종본.md · 혼밥페인포인트_최종본.md · 12_고객여정지도/voc/journey_map.html
자세한 쪽은 부록 1~4.""", sub="자료에서 문제까지 한 줄로"))

# 3 왜 해 볼 만한가 (포지셔닝 · 시장 · BM)
P.append(page("why", 3, "시장", ["기획"], "왜 해 볼 만한가",
"""<div class="col"><div class="qnum why3">
<div class="qn"><p class="k3">빈자리</p><p class="v">4곳 중 0곳</p><p class="c">1인분과 한 끼 가격을<br>함께 거르는 맛집 앱</p><p class="lab">직접 확인</p></div>
<div class="qn"><p class="k3">시장</p><p class="v">2,214억 원</p><p class="c">대구 혼밥 성인 77만 명의 1년 식당 혼밥<br>그중 동성로 68.6억 원</p><p class="lab">공개 통계 + 가정(한 끼 12,500원)</p></div>
<div class="qn"><p class="k3">수익</p><p class="v">월 5만 원</p><p class="c">가게가 내는 광고비, 이용자는 무료<br>대구 5%가 쓰면 1년 2,203만 원</p><p class="lab">가정</p></div>
</div></div>""",
"""압축해서 30초: "맛집 앱 4곳 중 1인분과 가격을 함께 거르는 곳은 없습니다. 대구에서 혼자 식당에서 먹는 돈은 1년 2,214억 원으로 계산했고, 돈은 이용자가 아니라 가게 광고비로 법니다."

[가정] 한 끼 12,500원(aT 최빈 구간 가운데), 광고비 월 5만 원, 이용률 1·5·10%(팀 가정). 동성로 391곳 기준으로 다시 계산하는 것은 남은 일.
SOM 68.6억 = 대구 × 동성로 식당 비중 3.1%(1,134 ÷ 36,592).
출처: 3_기획문서/혼밥_포지셔닝맵_시장규모_수익시뮬레이션_20261126.html · 10_에이전트/market/market_model.xlsx
자세한 쪽은 부록(포지셔닝 · 시장 규모 · BM).""", sub="빈자리 · 시장 · 수익을 숫자 셋으로"))

# 4 데이터 모으기 + 사람 확인
P.append(page("data", 4, "데이터", ["생성제작"], "데이터 모으기",
"""<div class="col"><div class="fstats f4">
<div class="fstat"><p class="fnum">1,134곳</p><p class="fcap">동성로 성내1~3동<br>식당 전부</p></div>
<p class="farr">→</p>
<div class="fstat"><p class="fnum">AI 판정</p><p class="fcap">Aside가 지도에서 1인분 메뉴 ·<br>‘혼밥하기 좋아요’ 수 확인</p></div>
<p class="farr">→</p>
<div class="fstat hot"><p class="fnum">391곳</p><p class="fcap">1인분 + 혼밥 후기 5명 이상<br>같은 가게는 합침</p></div>
<p class="farr">→</p>
<div class="fstat"><p class="fnum">17 / 21</p><p class="fcap">사람이 다시 확인해 맞음<br>틀린 4곳은 고침</p></div>
</div></div>""",
"""데이터: "동성로 식당 1,134곳을 AI가 지도 화면에서 하나씩 읽었습니다. 1인분 메뉴가 있고 혼밥 후기가 5명 이상인 391곳이 남았습니다. AI 판정을 그대로 믿지 않고 21곳을 사람이 다시 확인해 17곳이 맞았고, 틀린 4곳은 고쳤습니다."

캡차가 뜨면 프로그램은 멈추고 사람이 직접 풀었다.
[실측] 1_앱/db/넘겨주기_혼밥DB.md (391곳 = 성내1동 211 · 2동 169 · 3동 11) · 1_앱/db/사람확인_20261126.csv""",
sub="AI가 1,134곳을 읽고, 사람이 다시 확인했다", cls="m lay",
foot=("동성로_혼밥판정_전체_20261125.csv · 1_앱/db/make_db.py · 1_앱/db/사람확인_20261126.csv · 스킬 aside-browser",
      "Aside가 지도 화면에서 1인분 · 혼밥 후기 판정",
      "범위 · 기준(후기 5명) 정함, 캡차 풀기, 21곳 직접 확인")))

# 5 DB + 매주 갱신 + 백업
au = by_id["auto"]
steps = au[au.index('<div class="steps s5">'): au.index('<div class="chips">')].strip()
P.append(page("db", 5, "데이터", ["생성제작", "자동화발표"], "DB에 넣고 매주 갱신",
f"""<div class="col">
<div class="chips" style="margin:0 0 34px"><p class="chip">Supabase 391곳</p><p class="chip">남의 일기 · 찜은 안 보임 (RLS)</p><p class="chip">매주 백업 (GitHub Actions)</p></div>
{steps}
</div>""",
"""DB · 자동화: "391곳은 팀 공용 Supabase에 넣었고, 남의 일기와 찜은 보이지 않게 막았습니다. 그리고 매주 혼자 돌아갑니다. 인허가 자료로 새 가게와 폐업을 찾고, 새 가게는 AI가 지도에서 판정합니다. 후기가 부족한 새 가게는 2주, 4주, 8주 뒤에 다시 찾습니다. DB는 매주 GitHub로 백업합니다."

1·2단계는 Supabase 예약으로, 3~5단계는 PC를 켤 때 돈다(한계, 다음 할 일).
출처: Supabase honbap-dongseongro · 1_앱/db/supabase/001~015 · 1_앱/db/갱신/ · 1_앱/.github/workflows/supabase-backup.yml""",
sub="391곳을 공용 DB에 넣고, 새 가게 · 폐업은 매주 찾는다", cls="m lay",
foot=("1_앱/db/supabase/001_틀.sql ~ 015 · 1_앱/db/갱신/매주_갱신.py · 새가게_판정.py · 켤때_처리.py · .github/workflows/supabase-backup.yml",
      "DB · 갱신 코드 작성, 새 가게 지도 판정",
      "누가 무엇을 볼지, 다시 찾는 주기(2 · 4 · 8주) · 폐업 규칙")))

# 6 에이전트 (구조 + 가격·메뉴는 DB + 검증 8가지)
ag = by_id["p_agents"]
stack = ag[ag.index('<div class="stack">'): ag.index('<p class="pgn">')].strip()
P.append(page("agents", 6, "에이전트", ["생성제작"], "추천 에이전트",
stack,
"""에이전트: "추천은 에이전트 넷이 나눠 맡습니다. 날씨, 취향, 거리, 혼밥. 사용자가 고른 순위대로 33 · 27 · 20 · 13 · 7% 비중을 주고, 조율자가 상의를 거쳐 3곳을 고릅니다. 마지막에 검증 규칙 8가지를 통과해야 답을 보여 줍니다. 가격과 메뉴는 에이전트가 아니라 DB 데이터입니다."

'상의'는 정해진 규칙의 결과를 문장으로 보여 주는 것(LLM이 판단하지 않음). 같은 조건이면 같은 점수.
출처: 1_앱/agents/coordinator.py RANK_SHARE · verify_agent.py RULES R1~R8 · 코드 쪽은 부록""",
sub="점수와 검증은 규칙 코드 — 같은 조건이면 같은 점수", cls="m lay",
foot=("1_앱/agents/coordinator.py · weather_agent.py · taste_agent.py · distance_agent.py · solo_agent.py · verify_agent.py · 1_앱/db/혼밥점수.py",
      "에이전트 코드 작성 (Claude Code) · 교차 검토 (Codex)",
      "순위 비중 · 검증 규칙 8가지 · 가격 · 메뉴는 DB로")))

# 7 서비스 (셋 + 로그인·동의 + 이용 통계)
P.append(page("service", 7, "서비스", ["생성제작"], "서비스",
"""<div class="col"><div class="row">
<div class="svc"><h3>모바일 혼밥친구</h3><p class="own">손효민</p><p class="line">AI 추천 · 지도</p><p class="line">혼밥일기 · 찜 · 마이</p><p class="u">honbap-bapchingu-v2.vercel.app</p></div>
<div class="svc"><h3>웹 혼밥의 발견</h3><p class="own">이찬영</p><p class="line">가게 찾기</p><p class="line">혼밥일기 · 처리방침</p><p class="u">(혼밥의 발견 웹 주소, 12-02 닫음)</p></div>
<div class="svc"><h3>관리자</h3><p class="own">이찬영</p><p class="line">명단에 있는 구글 계정만</p><p class="line">이용 통계 · 광고</p><p class="u">(혼밥의 발견 웹 주소, 12-02 닫음)</p></div>
</div>
<p class="base">Supabase 하나 · 구글 로그인 · 가입 전 필수 동의 3개 · 이용 통계(추천 → 길찾기 비율) · 12-02 배포</p>
</div>""",
"""서비스: "이 DB와 추천을 세 화면에서 씁니다. 모바일 혼밥친구, 웹 혼밥의 발견, 관리자 화면입니다. 셋 다 같은 Supabase를 보고, 구글로 로그인하고, 가입 전에 필수 동의 3개를 받습니다. 추천을 본 사람 중 길찾기까지 누른 비율 같은 이용 통계도 개인 정보 없이 모읍니다. 12월 2일에 배포했습니다."

필수 동의 3개: 개인정보, AI에 보내는 내용, 만 14세. 이용 통계는 계정 · 이메일 · 위치와 연결하지 않음.
출처: 4_팀전달/손효민_모바일 · 4_팀전달/이찬영_웹관리자 · 1_앱/db/supabase/007_가입동의.sql · 008_이용통계.sql · 4_팀전달/팀전체/이용통계_보는법.md""",
sub="DB 하나를 세 화면이 함께 쓴다", cls="m lay",
foot=("1_앱/api/recommend.py · 1_앱/db/supabase/007_가입동의.sql · 008_이용통계.sql · 저장소 (비공개 앱 저장소) · lit-netizen/lit",
      "화면 · 서버 코드, 처리방침 초안",
      "로그인 · 동의 · 통계 항목 결정, 배포 뒤 확인")))

# 8 AI와 일한 방식 + 해 보고 바꾼 것
P.append(page("howai", 8, "AI와 일한 방식", [], "AI와 일한 방식",
"""<div class="col"><div class="row">
<div class="panel"><h3>누가 무엇을 맡았나</h3>
<p class="line"><b>사람</b> 범위 · 기준 · 규칙을 정하고, 캡차를 풀고, 결과를 확인</p>
<p class="line"><b>Claude Code</b> 관제: 일을 나누고 코드를 짜고 기록</p>
<p class="line"><b>Codex</b> 같은 코드를 따로 교차 검토</p>
<p class="line"><b>Aside</b> 지도 화면을 읽어 가게 판정</p>
<p class="line"><b>규칙 코드</b> 점수 · 검증은 AI 없이</p></div>
<div class="panel warm"><h3>해 보고 바꾼 것</h3>
<table class="tbl chg"><tr class="head"><th>처음</th><th>지금</th></tr>
<tr><td>대구 달서구</td><td>동성로 성내1~3동</td></tr>
<tr><td>취향 3문항</td><td>순위 5개 고르기 · 상의</td></tr>
<tr><td>가격 · 메뉴 에이전트</td><td>DB 데이터</td></tr>
<tr><td>새 가게 한 번 확인</td><td>2 · 4 · 8주 뒤 다시</td></tr>
<tr><td>앱 하나</td><td>모바일 · 웹 · 관리자 + DB 하나</td></tr>
</table></div>
</div></div>""",
"""AI와 일한 방식: "사람은 범위와 기준, 규칙을 정하고 결과를 확인했습니다. Claude Code가 일을 나누고 코드를 짰고, Codex가 같은 코드를 따로 검토했습니다. 지도 판정은 Aside가 했고, 점수와 검증은 AI 없이 규칙 코드로 돌렸습니다. 해 보면서 바꾼 것도 많습니다. 범위를 달서구에서 동성로로 좁혔고, 가격과 메뉴는 에이전트 대신 DB로 옮겼습니다."

스킬: aside-browser(수집), codex-team(Codex 작업자 병렬 · 교차 검증).
출처: 1_앱 커밋 기록 · 3_기획문서 · ~/.claude/skills/codex-team · aside-browser""",
sub="사람이 정하고, AI가 만들고, 다른 AI가 검토했다"))

# 9 라이브
P.append(page("live", 9, "라이브", ["자동화발표"], "라이브",
"""<div class="col"><div class="row">
<div class="live"><div class="ln1"><h3>① 처음 앱</h3><p class="ltm">0:40</p></div><p class="lay2">에이전트 상의</p><ol><li>순위 고르기</li><li>업종 · 예산</li><li>에이전트 상의</li><li>최종 3곳</li></ol><p class="u"><a href="(예전 앱 주소, 지금은 안 씀)">(예전 앱 주소, 지금은 안 씀)</a></p></div>
<div class="live"><div class="ln1"><h3>② 모바일 v2</h3><p class="ltm">1:05</p></div><p class="lay2">DB · 로그인</p><ol><li>구글 로그인 · 동의</li><li>추천</li><li>가게 열기</li><li>길찾기</li></ol><p class="u"><a href="https://honbap-bapchingu-v2.vercel.app">honbap-bapchingu-v2.vercel.app</a></p></div>
<div class="live"><div class="ln1"><h3>③ 웹 · 관리자</h3><p class="ltm">0:55</p></div><p class="lay2">일기 · 관리</p><ol><li>가게 찾기</li><li>혼밥일기</li><li>관리자 화면</li></ol><p class="u"><a href="(혼밥의 발견 웹 주소, 12-02 닫음)">(혼밥의 발견 웹 주소, 12-02 닫음)</a></p></div>
</div>
<p class="backup">안 되면 바로 그 서비스의 백업 녹화로 넘어갑니다</p>
</div>""",
"""라이브 2:40. 탭 셋을 미리 열고 로그인해 둔다. 서비스마다 백업 녹화를 따로 둔다.
① 처음 앱 0:40 — 순위 → 업종 · 예산 → 상의 → 최종 3곳
② 모바일 혼밥친구 v2 1:05 — 구글 로그인 · 동의 → 추천 → 가게 열기 → 길찾기
③ 웹 혼밥의 발견 0:55 — 가게 찾기 → 혼밥일기 → 관리자 화면
백업 녹화 셋을 이어 붙이면 제출용 시연 영상."""))

# 10 품질 · 보안 · 한계
P.append(page("quality", 10, "품질 근거", [], "믿을 수 있나",
"""<div class="col">
<div class="qnum">
<div class="qn"><p class="v">21곳 중 17곳</p><p class="c">사람이 다시 확인해 맞음<br>틀린 4곳은 고침</p><p class="lab">실측 · 사람 확인</p></div>
<div class="qn"><p class="v">8가지 · 21번</p><p class="c">검증 규칙 8가지<br>실제 앱 21번 모두 통과</p><p class="lab">실측 · 규칙 코드</p></div>
<div class="qn"><p class="v">47개</p><p class="c">웹 화면 시험<br>배포본과 같은 파일로 모두 통과</p><p class="lab">실측 · 자동 시험</p></div>
</div>
<div class="qrow">
<div class="panel"><h3>보안 통제</h3><ul><li>남의 일기 · 찜은 안 보임 (RLS)</li><li>가입 전 필수 동의 3개</li><li>관리자는 명단의 구글 계정만</li><li>비밀 키는 서버에만</li></ul></div>
<div class="panel warm"><h3>한계 하나: 1인석 정보 391곳 중 0곳</h3><ul><li>지도에 1인석 정보가 거의 없다</li><li>다음: 혼밥일기에 1인석 태그를 추가해 채울 예정</li><li>길찾기 · 찜이 많은 가게부터 사람이 먼저 확인</li></ul></div>
</div>
</div>""",
"""품질: "숫자 세 개로 말씀드리겠습니다. 사람이 다시 확인한 21곳 중 17곳이 맞았습니다. 검증 규칙 8가지는 실제 앱에서 21번 모두 통과했습니다. 웹 화면 시험 47개도 모두 통과했습니다. 한계도 하나 있습니다. 1인석 정보가 391곳 중 한 곳도 없습니다. 혼밥일기에 1인석 태그를 추가해서 사용자가 남긴 정보로 채울 계획입니다."

1인석 태그는 아직 안 만듦 — "예정"이라고 말한다.
비용(무료 플랜)은 확인 뒤에만 말한다.
출처: 1_앱/db/사람확인_20261126.csv · 1_앱/agents/verify_agent.py · 4_팀전달/이찬영_웹관리자/10_배포뒤_확인결과.md (화면 시험 47개) · 4_팀전달/팀전체/이용통계_보는법.md (top_stores)"""))

# 11 4단계 매핑
P.append(page("mapping", 11, "4단계 매핑", STEPS, "프로젝트 4단계 매핑",
"""<div class="body"><table class="tbl map4">
<tr class="head"><th style="width:12%">단계</th><th style="width:20%">산출물</th><th style="width:19%">AI가 한 일</th><th style="width:19%">우리가 한 일</th><th style="width:20%">파일</th><th style="width:10%">상태</th></tr>
<tr><td class="s">리서치</td><td>고객 글 285건 · 공개 통계 · 맛집 앱 비교</td><td>글 모으기 · 분류</td><td>기준(통계 2021년 이후, 글 3년 이내) · 확인</td><td class="p">2_데이터수집/혼밥_자료_단계별_20261120</td><td class="ok">바로 쓸 수 있음</td></tr>
<tr><td class="s">기획</td><td>페르소나 · 페인포인트 · 여정지도 · 시장 · BM</td><td>초안 · 그림 · 계산</td><td>근거 점검 · 범위를 동성로로</td><td class="p">00_페르소나_문서 · 12_고객여정지도 · 3_기획문서</td><td class="wip">보완 필요</td></tr>
<tr><td class="s">생성제작</td><td>혼밥 DB 391곳 · 에이전트 · 모바일 · 웹 · 관리자</td><td>판정 · 코드 · 교차 검토</td><td>21곳 확인 · 규칙 · 동의 · 배포</td><td class="p">1_앱/db · 1_앱/agents · 두 저장소</td><td class="ok">바로 쓸 수 있음</td></tr>
<tr><td class="s">자동화발표</td><td>매주 갱신 · 매주 백업 · 관제 · 발표</td><td>새 가게 판정 · 관제</td><td>주기 · 폐업 규칙 · 캡차</td><td class="p">1_앱/db/갱신 · .github/workflows</td><td class="wip">보완 필요</td></tr>
</table></div>""",
"""매핑: "지금까지 보여 드린 것을 4단계 표 한 장으로 정리했습니다. 리서치와 생성제작은 바로 쓸 수 있고, 기획은 페르소나 확정과 동성로 기준 수익 계산이, 자동화는 PC 없이 도는 것이 남았습니다."

매핑표 파일(단계별 파일 경로)은 따로 만들어 제출 묶음에 넣는다."""))

# 12 다시 해 볼 수 있게 · 다음 · 팀
P.append(page("next", 12, "다음 단계", [], "다시 해 볼 수 있게 · 다음 · 팀",
"""<div class="col">
<div class="last">
<div class="panel"><h3>다시 해 보는 순서</h3><ol><li>저장소 복제</li><li><code>.env</code> 채우기</li><li>시작 프롬프트로 새 세션</li></ol></div>
<div class="panel warm"><h3>다음 할 일</h3><ul><li>앱 · 웹 혼밥일기 합치기</li><li>1인석 태그</li><li>새 가게 판정을 PC 없이</li></ul></div>
<div class="panel"><h3>팀</h3><p class="line"><b>이재훈</b> 데이터 · 자동화 · Supabase</p><p class="line"><b>손효민</b> 모바일 앱</p><p class="line"><b>이찬영</b> 웹 · 관리자 · 에이전트 설계</p><p class="line"><b>이건협</b> 데이터 확인 · 검토</p></div>
</div>
<div class="urls"><p><a href="https://honbap-bapchingu-v2.vercel.app">honbap-bapchingu-v2.vercel.app</a></p><p><a href="(혼밥의 발견 웹 주소, 12-02 닫음)">(혼밥의 발견 웹 주소, 12-02 닫음)</a></p><p>GitHub k-1026/4P</p></div>
</div>""",
"""마무리: "같은 결과를 다시 내려면 저장소를 복제하고, .env를 채우고, 시작 프롬프트로 새 세션을 열면 됩니다. 다음에는 앱과 웹의 혼밥일기를 합치고, 1인석 태그를 붙이고, 새 가게 판정을 PC 없이 돌리겠습니다. 감사합니다."

예상 질문 3개
1) AI가 한 일과 팀원이 한 일? → 4~7쪽 아래 줄, 8쪽, 11쪽 표
2) 숫자는 어떻게 검증했나? → 21곳 사람 확인, 검증 규칙 8가지, 화면 시험 47개
3) 실제 데이터로 바꾸면 다시 할 것? → 폐업은 실제 데이터로 아직 0건 확인, 1인석 0곳, 새 가게 판정 PC 의존, 수익은 동성로 기준으로 다시 계산

README 시작 순서 · CLAUDE.md · 재현 시험 기록(핸드오프 묶음)은 발표 전에 만들어야 함."""))

APX = ["evidence", "p_persona", "pain", "journey", "valuechain", "positioning", "market", "p_bm",
       "mockup", "team", "appcode", "agentcode", "solocode", "verifycode", "userflow", "ufcmp", "p_product", "vcmap"]

apx_pages = []
for k, pid in enumerate(APX, 1):
    f = by_id[pid]
    f = re.sub(r'<div class="crumbs">.*?</div></div>\n', '', f, count=1, flags=re.S)
    f = re.sub(r'<p class="tag">[^<]*</p>', '<p class="tag">부록</p>', f, count=1)
    f = re.sub(r'<p class="pgn">[^<]*</p>', f'<p class="pgn">부록 {k}</p>', f, count=1)
    f = re.sub(r'<section id="([^"]+)"( class="([^"]*)")?', lambda m: f'<section id="{m.group(1)}" class="{(m.group(3) or "").strip()} apx"'.replace('class=" ', 'class="'), f, count=1)
    f = re.sub(r'<!-- ===== [^=]+ ===== -->', f'<!-- ===== 부록 {k} · {pid} ===== -->', f, count=1)
    apx_pages.append(f)

body = '<body>\n<p class="help">P 발표 모드 · ←/→ 넘기기 · N 발표자 메모 · Esc 나가기</p>\n<div class="deck">\n'
body += "".join(f'<div class="frame">\n{p}\n</div>\n' for p in P + apx_pages)
body += "</div>\n"
out = head + CSS + "</style>\n</head>\n" + body + tail
out = out.replace("<title>혼밥 발표 — 팀 4P</title>", "<title>혼밥 데모데이 발표 — 팀 4P</title>")
open(OUT, "w", encoding="utf-8").write(out)
print("pages", len(P), "appendix", len(apx_pages), "bytes", len(out.encode()))
