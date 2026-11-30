"""배포 전에 실행: 지금 화면(honbap-live/index.html)을 public 폴더로 복사한다.  python prepare_deploy.py"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
source = os.path.join(os.path.dirname(HERE), "honbap-live", "index.html")
target = os.path.join(HERE, "public", "index.html")
shutil.copyfile(source, target)
print("복사했어요:", target, f"{os.path.getsize(target):,} bytes")
