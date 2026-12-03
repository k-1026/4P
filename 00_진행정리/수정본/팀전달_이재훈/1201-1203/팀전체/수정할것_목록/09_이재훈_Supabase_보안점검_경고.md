# 09. Supabase 보안 점검 경고 정리

| | |
|---|---|
| 보낼 사람 | 없음 (**이재훈** 본인 확인용) |
| 고치는 사람 | 이재훈(Claude) |
| 어디 | Supabase `honbap-dongseongro` → Advisors |
| 급한 정도 | 낮음~보통 (지금 새는 곳은 없음, 정리할 것) |
| 언제 | 실제 사용자를 받기 전 |

## 12-01 점검 결과

| 경고 | 대상 | 판단 |
|---|---|---|
| 로그인 없이 부를 수 있는 함수 | `app.diary_rank` | 의도함 (명예의 전당 순위는 누구나 봄). 숫자만 돌려줌 |
| 로그인하면 부를 수 있는 함수 | `admin_members`, `admin_stats` | 안에서 관리자인지 확인하고 아니면 거절. 그대로 둬도 됨 |
| 〃 | `delete_my_account`, `seat_reports`, `visit_counts`, `cancel_signup` | 의도함. `visit_counts`는 남의 방문 수를 볼 수 있어 통합 때 범위 확인 |
| 규칙 없는 표 | `app.ai_usage`, `honbap.known_shops`, `private.admins` | 화면에서 못 보게 막힌 상태(의도함) |
| 비밀번호 유출 확인 꺼짐 | Auth | 비밀번호 가입을 안 쓰므로 해당 없음. 이메일 가입을 아예 끄는 것을 권함 |

## 할 일

1. Supabase → Authentication → Providers → **Email 가입 끄기** (구글만 쓰므로). 이재훈이 직접 합니다.
2. `visit_counts`가 남의 방문 수를 얼마나 보여 주는지 통합 때 확인
3. 조직 멤버 정리와 secret 키 새로 만들기 (실제 사용자 받기 전)
4. 관리자 명단 `private.admins` 채우기 (관리자 4명이 한 번 로그인한 뒤)
