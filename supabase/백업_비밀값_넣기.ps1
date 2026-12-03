# 혼밥 Supabase 백업 비밀값 2개를 GitHub에 넣고 백업을 한 번 돌린다 (2026-12-02)
# 비밀번호와 백업 암호는 화면·채팅에 나오지 않는다. 백업 암호는 내 문서 폴더의 파일에만 저장한다.
$ErrorActionPreference = 'Stop'
$repo = '(비공개 앱 저장소)'

# 접속 주소는 정해져 있다 (Session pooler, 서울). 비밀번호만 묻는다
Write-Host ''
Write-Host 'Supabase DB 비밀번호를 붙여 넣고 Enter를 누르세요. (입력해도 화면에 안 보여요)' -ForegroundColor Cyan
$sec = Read-Host '비밀번호' -AsSecureString
$pw = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
if (-not $pw) { throw '비밀번호가 비었어요.' }
$url = 'postgresql://postgres.<프로젝트ID>:' + [uri]::EscapeDataString($pw) + '@aws-1-ap-northeast-2.pooler.supabase.com:5432/postgres'
$pw = $null

# 백업 암호: 무작위 32자. 내 문서 폴더에 파일로 남긴다 (잃어버리면 백업을 열 수 없음)
$bytes = New-Object byte[] 24
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$pass = ([Convert]::ToBase64String($bytes)) -replace '[+/=]', 'x'
$file = Join-Path ([Environment]::GetFolderPath('MyDocuments')) '혼밥_백업암호_잃어버리지말것.txt'
if (Test-Path $file) { throw "$file 이 이미 있어요. 예전 암호일 수 있으니 지우지 말고 Claude에게 알려 주세요." }
Set-Content -Path $file -Value "혼밥 Supabase 백업 암호 (2026-12-02 만듦). 백업 파일을 열 때만 씀. 채팅·단톡에 올리지 말 것.`r`n$pass" -Encoding UTF8

gh secret set SUPABASE_DB_URL -R $repo --body $url
gh secret set BACKUP_PASSPHRASE -R $repo --body $pass
$url = $null; $pass = $null
Write-Host ''
Write-Host '비밀값 2개를 GitHub에 넣었어요.' -ForegroundColor Green
Write-Host "백업 암호는 여기 저장했어요: $file" -ForegroundColor Yellow
Write-Host '이 파일은 USB나 비밀번호 관리 앱 등 따로 안전한 곳에도 옮겨 두세요.'

gh workflow run supabase-backup.yml -R $repo --ref main
Write-Host ''
Write-Host '백업을 한 번 시작했어요. Claude에게 "돌렸어"라고 말해 주세요.' -ForegroundColor Green
