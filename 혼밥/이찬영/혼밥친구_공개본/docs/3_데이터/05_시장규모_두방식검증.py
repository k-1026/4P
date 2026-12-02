"""TAM 전국 · SAM 대구 · SOM 동성로를 하향식과 상향식으로 따로 계산한다 (단위 억 원/년)."""
PRICE = 11_000                       # 동성로 DB 1인 가격 중앙값 (전국 · 대구에도 같은 값 가정)
DAYS = 27.7 * 12                     # 경영실태 2025 표 2-22-1
VISITS = 56.6                        # 일반음식점 하루 방문 고객, 표 3-3-1
DINE_IN = 56.6 / (56.6 + 5.8 + 5.5)  # 방문 ÷ (방문 + 배달 + 포장) 근사, 표 3-3-1 · 3-4-1 · 3-5-1
SOLO_OWNER = 0.149                   # 업주 조사 1인, 일반음식점, 표 2-57-1 (고객 비율로 본 것은 해석)
TICKET = 15_400.3                    # 일반음식점 객단가, 표 3-2-1
SALES_RATIO = 28_931 / 25_526        # 일반음식점 ÷ 전체 평균 매출, 표 3-1-1
STORES, DB = 1134, 391

# 지역: (음식점 및 주점업 매출 억 원, 일반음식점 업체 비중, 20세 이상 인구, KREI 1인당 연 식당 혼밥 최소 · 독립 · 최대)
AREA = {"전국": (1_988_922.50, 0.509, 44_277_133, (3.26, 18.41, 32.64)),
        "대구": (77_032.52, 0.541, 2_017_888, (3.30, 18.08, 33.25))}
KREI_SHARE_DAEGU = (3.30 / 130.5, 18.08 / 130.5, 33.25 / 130.5)  # 식당 끼니 중 혼자


def solo_revenue_share(ratio):
    s = SOLO_OWNER
    return s * ratio / (s * ratio + 1 - s)


low, high = solo_revenue_share(PRICE / TICKET), solo_revenue_share(1)
print(f"방문 비중 {DINE_IN:.1%}, 혼자 매출 비중 {low:.1%} ~ {high:.1%}")
td = {}
for name, (sales, share, pop, freq) in AREA.items():
    base = sales * share * SALES_RATIO * DINE_IN
    td[name] = (base * low, base * high)
    bu = [pop * f * PRICE / 1e8 for f in freq]
    print(f"[{name}] 하향식 {td[name][0]:,.0f} ~ {td[name][1]:,.0f} | 상향식 최소 {bu[0]:,.0f} 독립가정 {bu[1]:,.0f} 최대 {bu[2]:,.0f}"
          f" | 하향식/독립가정 {td[name][0]/bu[1]:.2f} ~ {td[name][1]/bu[1]:.2f}")
daegu_rest = 36_592 * AREA["대구"][1]
w = (STORES / 36_592, STORES / daegu_rest)
for label, n in (("동성로 1,134곳", STORES), ("그중 DB 391곳", DB)):
    k = n / STORES
    t = (td["대구"][0] * w[0] * k, td["대구"][1] * w[1] * k)
    b = [n * VISITS * DAYS * s * PRICE / 1e8 for s in KREI_SHARE_DAEGU]
    print(f"[{label}] 하향식 {t[0]:,.0f} ~ {t[1]:,.0f} (비중 {w[0]:.1%}~{w[1]:.1%}) | 상향식 최소 {b[0]:,.0f} 독립가정 {b[1]:,.0f} 최대 {b[2]:,.0f}"
          f" | 하향식/독립가정 {t[0]/b[1]:.2f} ~ {t[1]/b[1]:.2f}")
print("391곳 광고 수입(만 원/년):", [(round(DB * r), round(DB * r) * 60) for r in (0.0339, 0.0546, 0.0573)])
E18_ALL, KREI_IND_M = 0.61 * 52, 84.3
print(f"독립 가정 점검: 25~39세 1인가구 남성 E18 {E18_ALL:.1f}회 ÷ KREI 독립 가정 {KREI_IND_M}회 = {E18_ALL/KREI_IND_M:.2f}")
