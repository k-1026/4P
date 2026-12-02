"""팀원과 함께 고칠 비공개 저장소용 폴더를 만든다 (키·사용자 데이터는 빼고, 가게 DB는 넣음)."""
import os
import re
import shutil

SRC = 'C:/Users/Green/Desktop/마이/'
DST = 'C:/Users/Green/Desktop/honbab-chingu/'
SKIP = {'__pycache__', '.vercel', 'public', 'photos', 'backup', 'users.json', 'diaries.json', 'usage.json', 'ads.json',
        'members.json', 'private_photos', 'revoked.json', 'storephotos.json', 'passwords.json', 'api_key.txt', 'weather_result.json', '앱데이터.json', '취향요약.json'}


def tree(rel):
    for name in sorted(os.listdir(SRC + rel)):
        if name in SKIP or name.endswith(('.bak', '.pyc', '.log', '.tmp')) or (name.startswith('.env') and name != '.env.example'):
            continue
        path = rel + '/' + name
        if os.path.isdir(SRC + path):
            tree(path)
        else:
            os.makedirs(os.path.dirname(DST + path), exist_ok=True)
            shutil.copyfile(SRC + path, DST + path)


for folder in ('honbap-live', 'honbap-vercel'):
    tree(folder)
os.makedirs(DST + 'honbap-vercel/public', exist_ok=True)
open(DST + 'honbap-vercel/public/.gitkeep', 'w').close()   # 화면은 배포 전에 prepare_deploy.py가 만든다

open(DST + '.gitignore', 'w', encoding='utf-8').write(
    '.env\n.env.*\n!.env.example\n.vercel\n__pycache__/\nhonbap-vercel/public/index.html\nhonbap-vercel/public/privacy.html\n'
    'honbap-vercel/data/users.json\nhonbap-vercel/data/diaries.json\nhonbap-vercel/data/usage.json\n'
    'honbap-vercel/data/ads.json\nhonbap-vercel/data/members.json\nhonbap-vercel/data/photos/\n')

open(DST + 'README.md', 'w', encoding='utf-8').write('''# 혼밥친구 (비공개)

팀원이 함께 고치는 저장소입니다. **비공개를 유지해 주세요.** 가게 DB와 지도 링크가 들어 있습니다.

## 폴더
- `honbap-live/index.html` : 앱 화면 전체
- `honbap-vercel/agents/` : 추천 에이전트와 서버, 시험(`test_*.py`)
- `honbap-vercel/` : 배포 설정

## 고치는 순서
1. 최신 내용을 받습니다: `git pull`
2. 새 가지를 만듭니다: `git switch -c 이름/바꾼내용`
3. 고치고 `honbap-vercel/agents`에서 시험을 돌립니다.
4. 올리고(`git push -u origin 가지이름`) **Pull request**를 만듭니다.
5. 저장소 주인이 확인하고 합친 뒤 **직접 배포**합니다. 올리기만 해서는 사이트가 바뀌지 않습니다.

## 하지 말 것
- 키, `.env` 파일, 사용자 데이터를 올리지 마세요.
- `main`에 바로 올리지 마세요.
- `honbap-vercel/data/store_ids.json`은 지우지 마세요 (일기·찜이 가게 번호를 씁니다).
''')

# 올리면 안 되는 값 검사
values = []
for line in open(SRC + 'honbap-vercel/.env', encoding='utf-8-sig'):
    m = re.match(r'#?\s*(GEMINI_API_KEY|SUPABASE_SERVICE_KEY|SESSION_SECRET\(Vercel용\)|KMA_API_KEY|KAKAO_JS_KEY|ADMIN_EMAILS)\s*[=:]\s*(\S+)', line)
    if m:
        values.append(m.group(2))
for path, pattern in ((SRC + 'config.js', r'[0-9a-f]{32}'), (SRC + 'weather-agent/api_key.txt', r'\S+')):
    if os.path.exists(path):
        values += re.findall(pattern, open(path, encoding='utf-8-sig').read())
values = [v for v in values if len(v) >= 12]
bad, count = [], 0
for folder, dirs, names in os.walk(DST):
    dirs[:] = [d for d in dirs if d != '.git']
    for name in names:
        count += 1
        raw = open(os.path.join(folder, name), 'rb').read()
        if any(v.encode() in raw for v in values) or re.search(rb'sb_secret_[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{20,}', raw):
            bad.append(os.path.relpath(os.path.join(folder, name), DST))
print('파일', count, '| 키가 들어간 파일', bad or '없음')
raise SystemExit(1 if bad else 0)
