"""배포 전에 실행: 지금 화면(honbap-live/index.html), 개인정보처리방침(privacy.html), PWA 파일(manifest.json·sw.js·아이콘)을 public 폴더로 복사한다.
python prepare_deploy.py"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(os.path.dirname(HERE), "honbap-live")
PUBLIC = os.path.join(HERE, "public")

source = os.path.join(LIVE, "index.html")
target = os.path.join(PUBLIC, "index.html")
shutil.copyfile(source, target)
print("복사했어요:", target, f"{os.path.getsize(target):,} bytes")

for name in ("privacy.html", "manifest.json", "sw.js"):
    shutil.copyfile(os.path.join(LIVE, name), os.path.join(PUBLIC, name))
os.makedirs(os.path.join(PUBLIC, "icons"), exist_ok=True)
for name in os.listdir(os.path.join(LIVE, "icons")):
    shutil.copyfile(os.path.join(LIVE, "icons", name), os.path.join(PUBLIC, "icons", name))
print("처리방침과 PWA 파일도 복사했어요: privacy.html, manifest.json, sw.js, icons/")

# 12-02 마이 탭 소개 영상: index.html 에 넣지 않고 따로 둔 파일
for name in ("promo.mp4", "promo-poster.jpg"):
    src = os.path.join(LIVE, name)
    if os.path.exists(src):
        shutil.copyfile(src, os.path.join(PUBLIC, name))
        print("소개 영상 파일도 복사했어요:", name, f"{os.path.getsize(src):,} bytes")
