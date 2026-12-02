# 목소리 전부 만들기 → 다듬기 → 영상 렌더 → 저장·공유용 파일까지 한 번에 (세션이 끝나도 계속 돌도록 따로 실행)
# 사용: powershell -File build_all.ps1 -Ver v12
param([string]$Ver = "v12")
$ErrorActionPreference = "Continue"
$env:PYTHONIOENCODING = "utf-8"
$py = "C:\Users\Green\.qwen-tts\venv\Scripts\python.exe"
$P = Split-Path -Parent $PSScriptRoot
$log = "$PSScriptRoot\build_$Ver.log"
"start $(Get-Date -Format HH:mm:ss)" | Out-File $log -Encoding utf8
& $py "$P\tts\make_voice.py" --all 2>&1 | Where-Object { "$_" -match '^\s*l\d|Error|Traceback' } | Out-File $log -Append -Encoding utf8
Remove-Item "$P\public\voice\*.wav"
& $py "$P\tts\speed.py" | Out-Null
& $py "$P\tts\trim.py" | Out-File $log -Append -Encoding utf8
& $py "$P\tts\chorus.py" | Out-Null
Set-Location $P
npx remotion render src/index.ts HonbapPromo "out/honbap_promo_$Ver.mp4" --codec=h264 --crf=18 --log=error 2>&1 | Select-Object -Last 5 | Out-File $log -Append -Encoding utf8
npx remotion ffprobe -v error -show_entries format=duration -of compact "out/honbap_promo_$Ver.mp4" | Out-File $log -Append -Encoding utf8
npx remotion ffmpeg -hide_banner -v error -y -i "out/honbap_promo_$Ver.mp4" -vn -ac 1 -ar 44100 "$PSScriptRoot\check_$Ver.wav"
& $py -c "import soundfile as sf,numpy as np,collections;y,sr=sf.read(r'$PSScriptRoot\check_$Ver.wav');d=np.abs(np.diff(y));t=[round(j/sr,1) for j in np.where(d>0.3)[0]];print('peak',round(abs(y).max(),3),'clip',int((abs(y)>0.99).sum()),'spikes',len(t),dict(collections.Counter(t)))" | Out-File $log -Append -Encoding utf8
Remove-Item "$PSScriptRoot\check_$Ver.wav"
npx remotion ffmpeg -hide_banner -v error -y -i "out/honbap_promo_$Ver.mp4" -c:v libx264 -crf 24 -preset slow -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart share/honbap_promo.mp4
"done $(Get-Date -Format HH:mm:ss)" | Out-File $log -Append -Encoding utf8
