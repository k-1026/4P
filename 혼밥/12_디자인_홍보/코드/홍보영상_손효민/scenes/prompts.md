# S1~S3 생성형 영상 프롬프트 (초안 v0.1)

상태: **장면 구성·프롬프트 사용자 확정(2026-11-25) / 영상 미생성 / 결과물 미승인.** `shortlist.md`를 찾지 못해, 사용자 선택에 따라 "골목 이야기"로 새로 구성했다. `storyboard_v1.md`의 S01~S03과는 다른 구성이며 원본은 수정하지 않았다.

## 공통 설정

- 화면비 9:16, 납품 1080×1920, 30fps, SDR Rec.709, H.264 MP4
- 각 장면 5초(150프레임), 합계 15초(450프레임)
- 이야기 흐름: S1 골목으로 들어간다 → S2 PEACOCK_01이 맞이한다 → S3 골목의 질감과 소리에 머문다
- 카피·자막·로고는 생성물에 넣지 않고 편집 단계에서 합성한다.
- 안전영역: x=108~972, y=220~1530
- 장소는 대구 약령시에서 착안한 **가상의 골목**이다. 실제 상점·간판을 재현한 것으로 표현하지 않는다.
- 비주얼 근거: `visual_rules.md`(영상 디자인은 승인 전 제안), `fixed.md`

### 근거 파일
- `C:\Users\Green\Desktop\peacock_brand_project\brand\visual\visual_rules.md`
- `C:\Users\Green\Desktop\peacock_brand_project\brand\character\fixed.md`

---

## S1. 골목 진입 (0~5초)

| 항목 | 내용 |
|---|---|
| 시작프레임 이미지 | `C:\Users\Green\Desktop\마이\video\previs\s1_frame001.png` (구도 기준. 회색 블록아웃) |
| 참조영상 | `C:\Users\Green\Desktop\마이\video\previs\s1_previs.mp4` (**카메라 움직임만** 참조) |
| 예상 생성횟수 | 약 5회 (추정) |

**한국어 설명:** 이른 오전, 약재 향이 감도는 듯한 좁은 골목으로 천천히 걸어 들어간다.

- **피사체 동작:** 사람과 캐릭터 없음. 매달린 약초 다발과 천 가림막만 약하게 흔들린다.
- **카메라:** 눈높이 1.6m, 35mm 렌즈 느낌(세로 화면, 가로 시야 약 32°·세로 약 54°). 골목 입구 바깥 2m에서 안쪽 6m까지 8m 직선 전진. 천천히 출발하고 천천히 멈춘다. 회전·흔들림·줌 없음.
- **공간과 빛:** 폭 4m 골목, 좌우 2층 상가 3채씩, 1층 처마와 지붕 처마, 2층의 납작한 간판. 부드러운 아침 측광, 따뜻한 하이라이트와 옅은 그늘.
- **스타일:** 실사 영화 톤, 낮은 대비, 따뜻한 중성색. 금색은 작은 반사에만 사용.
- **소리:** 조용한 골목의 공기음, 먼 새소리, 도입부에 맑은 벨 1회.

**생성 프롬프트 (English)**
```text
Vertical 9:16, 5 seconds. A narrow fictional herbal-medicine market alley inspired
by Daegu Yangnyeongsi, early morning. The alley is 4 meters wide with three
two-story shop buildings on each side, simple eaves above the ground floor and
roofline, flat blank signboards on the upper floor. Dried herb bundles hang under
the eaves. Photorealistic, soft warm morning side light, gentle shadows.
Camera: eye level 1.6 m, 35mm lens look, one straight forward dolly of 8 meters
down the center, starting 2 m outside the alley entrance and ending 6 m inside,
smooth ease-in and ease-out, no rotation, no zoom, no shake.
Use the reference video only for camera motion and spatial layout, not for its
gray untextured materials. No people, no characters, no readable text.
Audio: quiet alley ambience, distant birds, one soft bell chime at the start.
```

**변경하면 안 되는 캐릭터 특징:** 캐릭터 미등장. 공작새나 공작 장식을 임의로 넣지 않는다.

**금지요소:** 읽히는 글자·간판 문구·로고·워터마크, 실존 상호, 사람, 차량, 카메라 회전·점프컷, 벽이나 처마 통과, 건물이 늘어나거나 형태가 변하는 현상, 상품·효능 표현.

---

## S2. PEACOCK_01 등장 (5~10초)

| 항목 | 내용 |
|---|---|
| 시작프레임 이미지 | `C:\Users\Green\Desktop\peacock_brand_project\brand\character\reference\PEACOCK_01_REF_ORIGINAL.png` (캐릭터 기준 이미지) |
| 참조영상 | 없음 |
| 예상 생성횟수 | 약 8회 (추정. 외형 일관성 때문에 가장 많음) |

원본은 1254×1254 흰 배경이다. 시작프레임으로 바로 쓰면 흰 배경이 남을 수 있으므로, **원본을 변형 없이 골목 배경에 합성한 9:16 스틸**을 먼저 만드는 것을 권장한다(아직 만들지 않음).

**한국어 설명:** 부드럽게 흐려진 골목을 배경으로 PEACOCK_01이 우아하게 서서 한 번 눈을 깜빡이고 미소 짓는다.

- **피사체 동작:** 원본 포즈 유지. 자연스러운 눈깜빡임 1회, 아주 미세한 호흡과 보석 반사. 발은 바닥에 고정, 꼬리는 펼친 상태 유지.
- **카메라:** 정면 고정에 가까운 아주 느린 푸시인(화면 크기 변화 약 5%). 궤도 회전 없음. 머리깃·꼬리·발이 잘리지 않는 전신 구도.
- **공간과 빛:** S1 골목을 얕은 심도로 흐리게 처리. 캐릭터에는 중성 백색 소프트 키·필·림 조명. 발밑에 부드러운 접지 그림자.
- **스타일:** 캐릭터는 원본의 고급 3D 렌더풍 유지(실사 공작으로 바꾸지 않음). 배경만 실사 톤.
- **소리:** 섬세한 벨, 부드러운 현악 진입, 낮게 깔린 골목 공기음.

**고정 프롬프트 (fixed.md §8.1 원문)**
```text
Use the supplied reference image as the canonical identity of PEACOCK_01,
a luxurious anthropomorphic peacock mascot for a cosmetics brand.
Preserve the exact recognizable character identity, rounded oversized head,
slender neck, plump oval magenta-purple torso, two short golden feet,
two feathered wings, large violet eyes, sweeping dark plum eyelashes,
cream facial patches, pink blush, small golden beak and elegant smile.
Preserve exactly three asymmetrical golden crest feathers with purple gems,
the gold filigree tiara with a central violet gemstone and clear crystals,
paired violet drop earrings, ornate central chest necklace,
paired jeweled shoulder ornaments and paired gold ankle bracelets.
The large layered tail is attached behind the lower torso; its feather
pattern consists of a golden rim, magenta-purple field, golden-orange
inner teardrop and faceted purple gemstone center.
Maintain identical anatomy, local color placement, jewelry attachment points,
feather geometry and relative proportions across camera rotations.
High-end polished 3D illustration, pearlescent satin feathers, fine feather
texture, luminous faceted gemstones, reflective warm gold, neutral soft
studio lighting. Full body visible, no cropping, clean neutral background.
```

**장면 변수 (고정 프롬프트의 배경 지시를 이 장면에서만 대체)**
```text
Vertical 9:16, 5 seconds. Replace only the background: a softly blurred fictional
herbal-medicine alley with warm morning light, shallow depth of field. The
character keeps neutral soft lighting and its original colors, stands still in the
exact reference pose with a soft contact shadow, blinks once naturally, subtle
breathing and gemstone glints. Very slow push-in, no orbit. Full crest, tail and
feet stay inside the frame. No text.
Audio: delicate bell, soft strings entering, faint alley ambience.
```

**변경하면 안 되는 캐릭터 특징**
- 비대칭 머리깃 정확히 3개, 각 보라 보석 1개
- 금색 필리그리 티아라와 중앙 세로형 보라 보석
- 자주색 몸통(`#B51EAF`), 크림색 눈 주변(`#F6D1C6`), 분홍 볼(`#FC8EAF`)
- 큰 보라색 눈, 긴 검자주 속눈썹, 작은 금색 부리, 열린 미소
- 좌우 귀걸이, 중앙 목걸이, 좌우 어깨 장식, 좌우 발목 장식
- 날개 2개, 앞발가락 3개씩인 짧은 금색 발 2개
- 몸통 뒤 하부에서 뻗는 부채형 꼬리: 금색 테두리 → 자주색 → 황금·주황 물방울 → 보라 보석
- 머리·목·몸통 비율, 원본의 좌우 방향

**금지요소 (fixed.md §8.3 원문)**
```text
different character, blue or green peacock body, white belly, altered facial
markings, realistic wild bird anatomy, long legs, human hands, human lips,
teeth, extra limbs, extra eyes, extra crest feathers, missing jewelry,
redesigned tiara, relocated necklace, duplicated front-facing gems on back,
side-mounted tail, random feather pattern, changed body proportions,
mirrored asymmetric crest, floating ornaments, excessive bloom,
flat matte plastic, muddy colors, cropped feet, cropped crest, cropped tail,
text, watermark, logo, background clutter
```
추가 금지: 몸 회전, 후면·측면 노출, 꼬리 접기, 좌우 반전, 신체 워핑, 장신구 증식, 상품 등장.

---

## S3. 골목의 질감과 소리 (10~15초)

| 항목 | 내용 |
|---|---|
| 시작프레임 이미지 | `C:\Users\Green\Desktop\마이\video\previs\s1_frame150.png` (S1 종료 위치의 구도 참고용. 회색 블록아웃) |
| 참조영상 | 없음 |
| 예상 생성횟수 | 약 4회 (추정) |

**한국어 설명:** 골목 안에서 말린 약재와 오래된 나무, 종이의 결을 가까이 보며 주변 소리에 귀 기울인다.

- **피사체 동작:** 매달린 약초 다발이 바람에 살짝 흔들리고, 따뜻한 김이 천천히 오른다. 화면 안에 얼굴이 보이는 사람 없음.
- **카메라:** 50mm 느낌의 약재·나무 선반 근접. 왼쪽에서 오른쪽으로 짧고 느린 수평 이동, 약한 패럴랙스. 초점은 약재에 고정.
- **공간과 빛:** 처마 아래 상점 앞. 낮은 각도의 따뜻한 자연광, 공기 중 옅은 먼지, 부드러운 그림자.
- **스타일:** **실사 질감 강조.** 말린 뿌리와 잎의 주름, 나뭇결, 거친 종이 포대, 바랜 벽면. 과한 보정·만화풍·CG 광택 없음.
- **소리:** **주변음 중심, 음악 없음.** 약재가 바스락거리는 소리, 나무 서랍 여닫는 소리, 약재 써는 낮은 소리, 먼 발걸음, 알아들을 수 없는 생활 소음, 옅은 바람.

**생성 프롬프트 (English)**
```text
Vertical 9:16, 5 seconds. Photorealistic close-up inside a narrow fictional Korean
herbal-medicine alley. Dried roots and leaves in bamboo trays, bundled herbs under
a wooden eave, weathered wood grain, coarse paper sacks, faded wall texture,
a little warm steam rising. Natural low-angle warm sunlight, faint dust in the air.
50mm lens look, shallow depth of field, short slow lateral slide from left to
right, focus held on the herbs. Natural documentary realism, true-to-life texture,
no stylization. No people's faces, no characters, no readable text.
Audio: ambient sound only, no music: rustling dried herbs, a wooden drawer
sliding, quiet chopping, distant footsteps, unintelligible background murmur,
light breeze.
```

**변경하면 안 되는 캐릭터 특징:** 캐릭터 미등장. 공작새나 공작 장식을 임의로 넣지 않는다.

**금지요소:** 읽히는 글자·로고·워터마크, 실존 상호, 얼굴이 식별되는 사람, 손가락이 보이는 조작 장면, 음악, 알아들을 수 있는 대사, 약재의 효능·치료 주장, 상품 노출, 녹는 듯한 형태 변화, 과도한 블룸.

---

## 생성 전 확인 사항

| 항목 | 상태 |
|---|---|
| 생성 도구의 시작프레임·참조영상·소리 지원 여부 | 미확인. 소리를 지원하지 않으면 후반에 별도 합성 |
| S2 합성 시작 스틸 | 미제작 |
| S1·S3 실사 시작 스틸 | 미제작. 회색 블록아웃을 그대로 넣으면 회색 질감이 남을 수 있음 |
| S2 배경 | 골목 배경은 `visual_rules.md`의 딥 플럼/아이보리 배경 제안과 다름. 승인 필요 |
| 원본 이미지·음원·생성 도구 상업 이용권 | 미확인 |
| 외형·결과물 QA | NOT_CHECKED (결과물 없음) |

생성 횟수 합계는 약 17회(추정)이며 시작 스틸 제작은 별도다. 생성할 때마다 모델·버전, seed, 설정, 결과 승인 여부를 기록한다.
