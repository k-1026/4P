# 복제 모델 다운로드가 끝나길 기다린 뒤 → 같은 목소리로 모든 대사 → 다듬기 → 렌더 → 소리 확인 → 기능별 자르기 → 공유용 파일
# 세션이 끝나도 계속 돌도록 따로 실행한다. 진행 기록: tts\build_<Ver>.log
param([string]$Ver = "v13")
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
$py = "C:\Users\Green\.qwen-tts\venv\Scripts\python.exe"
$T = $PSScriptRoot
$P = Split-Path -Parent $T
$log = "$T\build_$Ver.log"
function Log($m) { $m | Out-File $log -Append -Encoding utf8 }
"start $(Get-Date -Format HH:mm:ss)" | Out-File $log -Encoding utf8
while (-not (Select-String -Path "$T\dl_base.log" -Pattern "^done" -Quiet -ErrorAction SilentlyContinue)) {
  if (-not (Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'dl_base' })) {
    Log "download not running -> restart"
    Start-Process $py -ArgumentList "`"$T\dl_base.py`"" -RedirectStandardOutput "$T\dl_base.log" -RedirectStandardError "$T\dl_base.err" -WindowStyle Hidden -Wait
  } else { Start-Sleep 10 }
}
Log "model ready $(Get-Date -Format HH:mm:ss)"
New-Item -ItemType Directory -Force "$T\raw" | Out-Null
& $py "$T\make_clone.py" 2>&1 | Where-Object { "$_" -match '^\s*l\d|Error|Traceback' } | ForEach-Object { Log "$_" }
Remove-Item "$P\public\voice\*.wav"
& $py "$T\speed.py" | Out-Null
& $py "$T\trim.py" | ForEach-Object { Log "$_" }
& $py "$T\chorus.py" | Out-Null
Set-Location $P
npx remotion render src/index.ts HonbapPromo "out/honbap_promo_$Ver.mp4" --codec=h264 --crf=18 --log=error 2>&1 | Select-Object -Last 5 | ForEach-Object { Log "$_" }
npx remotion ffmpeg -hide_banner -v error -y -i "out/honbap_promo_$Ver.mp4" -vn -ac 1 -ar 44100 "$T\check.wav"
& $py -c "import soundfile as sf,numpy as np,collections;y,sr=sf.read(r'$T\check.wav');d=np.abs(np.diff(y));t=[round(j/sr,1) for j in np.where(d>0.3)[0]];print('len',round(len(y)/sr,2),'peak',round(abs(y).max(),3),'clip',int((abs(y)>0.99).sum()),'spikes',len(t),dict(collections.Counter(t)))" | ForEach-Object { Log "$_" }
Remove-Item "$T\check.wav"
npx remotion ffmpeg -hide_banner -v error -y -i "out/honbap_promo_$Ver.mp4" -c:v libx264 -crf 24 -preset slow -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart share/honbap_promo.mp4
# (12-02 사용자 결정: 기능별로 끊지 않음)
Log "done $(Get-Date -Format HH:mm:ss)"
