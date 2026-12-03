# 혼밥친구(앱) 서버 저장소 백업: DB 주소를 다시 넣고 백업을 한 번 돌린다 (2026-12-02, 손효민 님용)
# 12-02 실행이 "password authentication failed"로 실패해서 만든 것. 백업 암호(BACKUP_PASSPHRASE)는 이미 있으니 건드리지 않는다.
# 주소 틀과 비밀번호를 따로 받아, 비밀번호에 기호가 있어도 주소가 깨지지 않게 넣는다. 값은 화면·채팅에 나오지 않는다.
$ErrorActionPreference = 'Stop'
$repo = '(비공개 앱 저장소)'

gh auth status 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'gh에 로그인되어 있지 않아요. 먼저 "gh auth login"을 실행해 주세요.' }
if (-not ((gh secret list -R $repo) -match '^BACKUP_PASSPHRASE\s')) { throw '백업 암호가 없어요. 먼저 백업_암호_넣기.ps1을 실행해 주세요.' }

Write-Host ''
Write-Host '[1/2] Supabase → 위쪽 Connect → Method를 "Session pooler"로 바꾼 뒤 보이는 주소를 그대로 붙여 넣고 Enter' -ForegroundColor Cyan
Write-Host '      [YOUR-PASSWORD] 글자는 그대로 두세요. (이 주소에는 비밀번호가 없어서 화면에 보여도 괜찮아요)'
$tpl = (Read-Host '주소').Trim()
if (-not $tpl.Contains('[YOUR-PASSWORD]')) { throw '[YOUR-PASSWORD] 글자가 있는 주소를 붙여 넣어 주세요. (비밀번호는 다음 칸에서 따로 받아요)' }
if ($tpl -notmatch '^<DB주소>') {
  throw '주소 모양이 달라요. Method를 "Session pooler"로 바꿨는지, 사용자 이름이 postgres.(프로젝트 번호) 모양인지 봐 주세요.'
}

Write-Host ''
Write-Host '[2/2] DB 비밀번호를 붙여 넣고 Enter (화면에 안 보여요)' -ForegroundColor Cyan
Write-Host '      모르면: Supabase → Database → Settings → Reset database password 로 새로 만들고 복사해 오세요.'
$sec = Read-Host '비밀번호' -AsSecureString
$pw = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
if (-not $pw) { throw '비밀번호가 비었어요.' }
$url = $tpl.Replace('[YOUR-PASSWORD]', [uri]::EscapeDataString($pw))   # 기호가 있어도 주소가 깨지지 않게
$pw = $null
gh secret set SUPABASE_DB_URL -R $repo --body $url
$url = $null
Write-Host 'DB 주소를 다시 넣었어요.' -ForegroundColor Green

gh workflow run supabase-backup.yml -R $repo --ref main
Write-Host '백업을 시작했어요. 1~2분 기다려요…'
Start-Sleep -Seconds 8
$runId = gh run list -R $repo --workflow supabase-backup.yml --limit 1 --json databaseId --jq '.[0].databaseId'
gh run watch $runId -R $repo --exit-status --interval 10 | Out-Null
if ($LASTEXITCODE -eq 0) {
  Write-Host '백업 성공! 이재훈에게 "백업 됐어요"라고 알려 주세요.' -ForegroundColor Green
} else {
  Write-Host "백업이 또 실패했어요. 이재훈에게 '실패, 실행 번호 $runId'라고만 알려 주세요." -ForegroundColor Red
}
