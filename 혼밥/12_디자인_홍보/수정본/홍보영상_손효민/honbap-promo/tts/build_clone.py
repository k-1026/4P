"""같은 목소리로 모든 대사 → 다듬기 → 렌더 → 소리 확인 → 공유용 파일까지 한 번에.
콘솔 창 없이(pythonw) 따로 실행해서, 세션이 끝나거나 창 닫기 신호가 와도 멈추지 않게 한다.
진행 기록: tts/build_<ver>.log

사용: pythonw build_clone.py v13
"""
import subprocess
import sys
import time
from pathlib import Path

VER = sys.argv[1] if len(sys.argv) > 1 else "v13"
T = Path(__file__).resolve().parent
P = T.parent
PY = r"C:\Users\Green\.qwen-tts\venv\Scripts\python.exe"
NOWIN = 0x08000000  # CREATE_NO_WINDOW
LOG = T / f"build_{VER}.log"


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg.rstrip() + "\n")


def run(args, cwd=T, shell=False, keep=None):
    out = subprocess.run(args, cwd=cwd, shell=shell, capture_output=True, creationflags=NOWIN,
                         env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    text = (out.stdout + out.stderr).decode("utf-8", "replace")
    for line in text.splitlines():
        if keep is None or keep(line):
            log(line)
    return out.returncode


LOG.write_text(f"start {time.strftime('%H:%M:%S')}\n", encoding="utf-8")
run([PY, str(T / "make_clone.py")], keep=lambda l: l.lstrip().startswith("l") or "Error" in l or "Traceback" in l)
for f in (P / "public" / "voice").glob("*.wav"):
    f.unlink()
run([PY, str(T / "speed.py")], keep=lambda l: False)
run([PY, str(T / "trim.py")])
run([PY, str(T / "chorus.py")], keep=lambda l: False)
mp4 = f"out/honbap_promo_{VER}.mp4"
run(f"npx remotion render src/index.ts HonbapPromo {mp4} --codec=h264 --crf=18 --log=error", cwd=P, shell=True)
chk = T / "check.wav"
run(f'npx remotion ffmpeg -hide_banner -v error -y -i {mp4} -vn -ac 1 -ar 44100 "{chk}"', cwd=P, shell=True)
run([PY, "-c", "import soundfile as sf,numpy as np,collections;y,sr=sf.read(r'%s');d=np.abs(np.diff(y));"
     "t=[round(j/sr,1) for j in np.where(d>0.3)[0]];print('len',round(len(y)/sr,2),'peak',round(abs(y).max(),3),"
     "'clip',int((abs(y)>0.99).sum()),'spikes',len(t),dict(collections.Counter(t)))" % chk])
chk.unlink(missing_ok=True)
run(f"npx remotion ffmpeg -hide_banner -v error -y -i {mp4} -c:v libx264 -crf 24 -preset slow -pix_fmt yuv420p "
    f"-c:a aac -b:a 160k -movflags +faststart share/honbap_promo.mp4", cwd=P, shell=True)
log(f"done {time.strftime('%H:%M:%S')}")
