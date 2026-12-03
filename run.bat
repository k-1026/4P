@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo 혼밥친구를 켭니다. 브라우저에서 http://localhost:8770 이 열려요. 끄려면 이 창을 닫으세요.
where python > nul 2> nul
if %errorlevel%==0 (
  python run.py %*
) else (
  py -3 run.py %*
)
pause
