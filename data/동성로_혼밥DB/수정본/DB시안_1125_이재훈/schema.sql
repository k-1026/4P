-- 혼밥 DB 시안 (2026-11-25). 팀 확정 아님.
CREATE TABLE 설정(이름 TEXT PRIMARY KEY, 값 TEXT NOT NULL);

CREATE TABLE 식당(
  식당ID TEXT PRIMARY KEY, 상호 TEXT NOT NULL, 지도상호 TEXT, 구군 TEXT NOT NULL, 도로명주소 TEXT NOT NULL,
  위도 REAL, 경도 REAL, 좌표근거 TEXT, 업종 TEXT, 일차ID TEXT,
  지점상태 TEXT NOT NULL CHECK(지점상태 IN ('맞음','확인 필요','못 찾음')));

-- 근거 한 줄 = 한 곳에서 본 한 가지 사실. 리뷰 원문은 넣지 않고 요지만 적는다.
CREATE TABLE 근거(
  근거ID INTEGER PRIMARY KEY, 식당ID TEXT NOT NULL REFERENCES 식당(식당ID),
  항목 TEXT NOT NULL CHECK(항목 IN ('최소주문','일인메뉴','혼자입장','좌석')),
  적용범위 TEXT CHECK(적용범위 IN ('가게전체','첫주문','특정메뉴','범위모름')),
  메뉴명 TEXT, 인분 INTEGER CHECK(인분 IS NULL OR 인분>=1), 값 TEXT CHECK(값 IN ('가능','불가') OR 값 IS NULL),
  가격 INTEGER, 요지 TEXT NOT NULL,
  출처 TEXT NOT NULL CHECK(출처 IN ('메뉴글','메뉴사진','사장답글','리뷰','배달메뉴','검색추정','이전판정')),
  주소링크 TEXT, 글날짜 TEXT, 본날 TEXT NOT NULL,
  상태 TEXT NOT NULL CHECK(상태 IN ('사람확인','검토전','추정')), 확인자 TEXT,
  CHECK(상태<>'사람확인' OR 확인자 IS NOT NULL),
  CHECK(항목<>'최소주문' OR (인분 IS NOT NULL AND 적용범위 IS NOT NULL)),
  CHECK(적용범위 IS NULL OR 적용범위<>'특정메뉴' OR 메뉴명 IS NOT NULL),
  CHECK(항목<>'혼자입장' OR 값 IS NOT NULL));

-- 찾아봤는데 없던 것도 남긴다. 없음은 불가가 아니다.
CREATE TABLE 검색기록(
  기록ID INTEGER PRIMARY KEY, 식당ID TEXT NOT NULL REFERENCES 식당(식당ID), 찾은날 TEXT NOT NULL,
  찾은곳 TEXT NOT NULL, 결과 TEXT NOT NULL CHECK(결과 IN ('있음','없음','못 찾음','막힘')), 메모 TEXT);

-- 쓸 수 있는 근거: 배달 메뉴 제외, 3년 지난 글 제외. 날짜 모르는 것은 남기되 표시한다.
CREATE VIEW 유효근거 AS
SELECT g.*, (글날짜 IS NULL) AS 날짜모름 FROM 근거 g
WHERE 출처<>'배달메뉴' AND (글날짜 IS NULL OR 글날짜>=(SELECT 값 FROM 설정 WHERE 이름='글날짜_하한'));
