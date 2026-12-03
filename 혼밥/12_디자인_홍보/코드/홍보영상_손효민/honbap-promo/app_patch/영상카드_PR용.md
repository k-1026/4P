# 마이 탭 소개 영상 카드 — 나중에 개인 저장소 PR로 넣을 부분

2026-12-02 메인 세션 안내: 이번 배포에는 넣지 않는다. GitHub main 최신본(PR #8·#9 포함) 위에 아래 부분만 얹어 PR로 낸다.
`마이` 폴더의 앱 파일에는 넣었다가 되돌렸다 (메인 세션이 main을 그대로 배포하므로 섞이지 않게).

## 파일
- `honbap-live/promo.mp4` : 앱용 영상 (720×1280, crf 27, AAC 96k, 약 3MB). 이 폴더의 promo.mp4 를 쓴다.
- `honbap-live/promo-poster.jpg` : 재생 전 그림 (영상 4초 장면).
- 실제 가게 이름·실제 지도는 영상에 없음 (가게·점수·일기는 영상용 예시, 지도는 그림) → 4P 공개 저장소에도 올려도 됨.

## honbap-live/index.html
1. 마이 화면 `#mySaved` 카드 바로 다음, `#myAccount` 앞에:
```html
      <!-- 12-02 앱 소개 영상: 영상은 index.html 밖의 promo.mp4 파일. 처음엔 접혀 있고 '영상 보기'로 펼친다. 재생을 눌러야 받는다 (preload=none) -->
      <div class="mycard" id="myPromo">
        <div class="mc-h"><span>🎬 혼밥친구 소개 영상</span><small>1분</small></div>
        <div id="promoBox" hidden><video src="promo.mp4" poster="promo-poster.jpg" controls playsinline preload="none" aria-label="혼밥친구 소개 영상"></video></div>
        <button type="button" class="svmore" aria-expanded="false" aria-controls="promoBox" onclick="togglePromo(this)">영상 보기 ▾</button>
      </div>
```
2. CSS `#v-my .mc-h span{font-size:15px}` 다음 줄에:
```css
#myPromo .svmore{padding-top:6px}
#myPromo video{display:block;width:100%;max-height:72vh;aspect-ratio:9/16;object-fit:contain;border-radius:16px;background:#1a1410}
```
3. `function go(v){` 바로 위에 함수, 그리고 `curView=v;` 다음 줄에 멈춤:
```js
// 마이 → 소개 영상 펼치기/접기 (접으면 재생 멈춤)
function togglePromo(btn){
  const box=document.getElementById('promoBox'),open=box.hidden;
  box.hidden=!open;btn.setAttribute('aria-expanded',String(open));btn.textContent=open?'접기 ▴':'영상 보기 ▾';
  if(!open){const pv=box.querySelector('video');if(!pv.paused)pv.pause();}
}
```
```js
  if(v!=='my'){const pv=document.querySelector('#myPromo video');if(pv&&!pv.paused)pv.pause();}  // 다른 탭으로 가면 소개 영상 멈춤
```

## honbap-vercel/prepare_deploy.py (맨 끝에)
```python
# 12-02 마이 탭 소개 영상: index.html 에 넣지 않고 따로 둔 파일
for name in ("promo.mp4", "promo-poster.jpg"):
    src = os.path.join(LIVE, name)
    if os.path.exists(src):
        shutil.copyfile(src, os.path.join(PUBLIC, name))
        print("소개 영상 파일도 복사했어요:", name, f"{os.path.getsize(src):,} bytes")
```

## 마이/tools/sync_4p.py (FILES 목록 뒤에)
```python
# 12-02 마이 탭 소개 영상 (가게 이름·점수는 영상용 예시, 지도는 그림이라 공개 저장소에 올려도 됨)
FILES += [f for f in ('honbap-live/promo.mp4', 'honbap-live/promo-poster.jpg') if os.path.exists(SRC + f)]
```

## 확인한 것 (PC, 2026-12-02)
- 마이 탭에서 접힘 → '영상 보기 ▾' 누르면 펼쳐지고 '접기 ▴', 접거나 다른 탭으로 가면 재생 멈춤.
- 로컬 run_local_live.py 서버는 일반 파일을 내보내지 않아 promo.mp4 가 404 → `python -m http.server 8010` 에서 확인함. Vercel 은 public 폴더 파일을 그대로 내보낸다.
