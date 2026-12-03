# 혼밥친구(앱) 서버 저장소 백업: 백업 암호를 GitHub에 넣고 백업을 한 번 돌린다 (2026-12-02, 손효민 님용)
# 손효민 님 PC에서, 손효민 님 GitHub 계정으로 로그인된 gh로 실행한다.
# 암호와 DB 주소는 화면·채팅에 나오지 않는다. 백업 암호는 내 문서 폴더의 파일에만 저장한다.
$ErrorActionPreference = 'Stop'
$repo = 'shm4630/honbab-chingu'

# 0. gh 로그인 확인
gh auth status 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'gh에 로그인되어 있지 않아요. 먼저 "gh auth login"을 실행해 주세요.' }

# 1. DB 주소가 없으면 받는다 (이미 있으면 건드리지 않음)
$have = gh secret list -R $repo
if (-not ($have -match '^SUPABASE_DB_URL\s')) {
  Write-Host ''
  Write-Host '[DB 주소] Supabase Connect 창(Session pooler)의 주소를 비밀번호까지 넣은 채로 붙여 넣고 Enter (화면에 안 보여요)' -ForegroundColor Cyan
  $sec = Read-Host '주소' -AsSecureString
  $url = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
  if ($url -notmatch '^postgresql://.+@.+:5432/postgres$' -or $url.Contains('[YOUR-PASSWORD]')) { throw '주소 모양이 달라요. [YOUR-PASSWORD] 자리에 비밀번호를 넣었는지 확인해 주세요.' }
  gh secret set SUPABASE_DB_URL -R $repo --body $url
  $url = $null
  Write-Host 'DB 주소를 넣었어요.' -ForegroundColor Green
} else {
  Write-Host 'DB 주소(SUPABASE_DB_URL)는 이미 있어요. 그대로 둬요.'
}

# 2. 백업 암호: 무작위 32자. 내 문서 폴더에 파일로 남긴다 (잃어버리면 백업을 열 수 없음)
$file = Join-Path ([Environment]::GetFolderPath('MyDocuments')) '혼밥친구_서버백업암호_잃어버리지말것.txt'
if (Test-Path $file) { throw "$file 이 이미 있어요. 예전 암호일 수 있으니 지우지 말고 이재훈에게 알려 주세요." }
$bytes = New-Object byte[] 24
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$pass = ([Convert]::ToBase64String($bytes)) -replace '[+/=]', 'x'
Set-Content -Path $file -Value "혼밥친구 서버 저장소 백업 암호 (2026-12-02 만듦). 백업 파일을 열 때만 씀. 채팅·단톡에 올리지 말 것.`r`n$pass" -Encoding UTF8
gh secret set BACKUP_PASSPHRASE -R $repo --body $pass
$pass = $null
Write-Host ''
Write-Host '백업 암호를 GitHub에 넣었어요.' -ForegroundColor Green
Write-Host "백업 암호는 여기 저장했어요: $file" -ForegroundColor Yellow
Write-Host '이 파일은 USB나 비밀번호 관리 앱 등 따로 안전한 곳에도 옮겨 두세요.'

# 3. 백업을 한 번 돌리고 끝날 때까지 본다
gh workflow run supabase-backup.yml -R $repo --ref main
Write-Host ''
Write-Host '백업을 시작했어요. 1~2분 기다려요…'
Start-Sleep -Seconds 8
$runId = gh run list -R $repo --workflow supabase-backup.yml --limit 1 --json databaseId --jq '.[0].databaseId'
gh run watch $runId -R $repo --exit-status --interval 10 | Out-Null
if ($LASTEXITCODE -eq 0) {
  Write-Host '백업 성공! GitHub → Actions → "매주 서버 저장소 백업"의 Artifacts에 백업 파일이 있어요. 이재훈에게 "백업 됐어요"라고 알려 주세요.' -ForegroundColor Green
} else {
  Write-Host "백업이 실패했어요. 이재훈에게 '실패, 실행 번호 $runId'라고만 알려 주세요." -ForegroundColor Red
}
