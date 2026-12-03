# 영수증 정산 (가칭) — 팀 재(무)재(경)이야

법인카드 없는 학생회·동아리·소규모 팀을 위한 영수증 이미지 기반 지출 정산 PWA.
영수증 촬영 → OCR → 확인·수정 → 품목별 계정 분류 → 승인 → 결제자별 환급 집계.

> 📄 범위·규칙·모델: [docs/PROJECT.md](docs/PROJECT.md) · 설계 결정과 이유: [docs/DECISIONS.md](docs/DECISIONS.md)

**지금 되는 것 (3단계까지)**: 회원가입·로그인 → 조직 만들기/초대 코드로 참여 → 역할·계정과목(예산) 관리 →
영수증 촬영·업로드 → **실제 OCR 인식**(PaddleOCR — 설치한 PC만, 나머지는 고정 샘플) → 확인·수정 → 임시 저장 / 제출 → 지출 목록
· 노트북 한 대를 팀 공용 서버로 (같은 와이파이·다른 와이파이·LTE에서 접속)

| 구성 | 기술 |
|---|---|
| frontend | React 19 + Vite 8 + TypeScript, react-router 8, TanStack Query 5, vite-plugin-pwa |
| backend | Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, pytest |
| DB | SQLite (`backend/data/app.db`, 설치 불필요) — 설정 한 줄로 PostgreSQL 전환 가능 |

---

## 처음 한 번: 설치

**1. Git** — https://git-scm.com (Windows 설치 옵션은 전부 기본값)

**2. Node.js·Python — 따로 설치 안 해도 됨**
- 더블클릭 실행 파일(아래 "매일: 실행")이 처음 실행될 때 없으면 **물어보고 이 프로젝트의 `.tools` 폴더에 받는다** (Enter = 예)
  - Node.js를 묻는 줄은 영어로 나온다: `Download it now? [Y/n]` (.bat 파일은 한글이 깨져서). 나머지 질문은 한글
  - Node.js 24 LTS(휴대용, nodejs.org 공식 파일) / Python 3.13(휴대용, uv로 설치) — 받은 파일은 SHA-256으로 확인
  - **관리자 권한 필요 없음**, 컴퓨터에 설치되지 않고 PATH·레지스트리도 안 건드림. 지우려면 `.tools` 폴더만 지우면 됨
  - 처음 한 번 인터넷으로 약 100MB를 받느라 몇 분 더 걸린다. Windows는 10(1803) 이상 필요(curl·tar 내장)
- 이미 Node.js 22.22 이상 / Python 3.13(또는 3.12)이 깔려 있으면 그걸 쓴다 (Python 3.14 이상은 PaddleOCR 미지원이라 휴대용을 대신 씀)
- 터미널에서 `npm run ...` 명령을 직접 치려면(OCR 담당 등) Node.js 24 LTS를 https://nodejs.org 에서 설치해야 한다
  - (Windows) PowerShell에서 npm을 치려면 한 번만: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` → `Y`
- 컴퓨터 Python이 깨졌거나 휴대용으로 강제하려면: `backend/.venv` 폴더를 지우고, 환경변수 `SETUP_PYTHON=portable`로 setup 실행

**3. 코드 받기** — 비공개 레포라 GitHub 메일로 온 초대를 먼저 수락하고, 처음엔 GitHub 로그인 창이 뜨면 로그인
```
git clone https://github.com/nokzzeup/receipt-settlement.git
cd receipt-settlement
```
- (Windows) **OneDrive 안(바탕 화면·문서가 OneDrive로 동기화되는 PC가 많음)이나 한글이 들어간 경로는 피하기** →
  `C:\dev` 같은 곳에서 받기 (`mkdir C:\dev` → `cd C:\dev` → 위 명령). OneDrive는 설치 파일 수만 개(약 2GB)를 계속 동기화하고,
  한글 경로는 Windows에서 일부 C++ 도구가 파일을 못 여는 경우가 있음(실제 OCR 모델은 그래서 자동으로 영문 경로에 따로 받음). 이런 위치면 실행 창에 `[주의] 프로젝트 폴더 위치`가 뜬다

**4. 실행** — 아래 "매일: 실행"과 같음. 처음 한 번은 빠진 것(Node.js·Python, 파이썬 가상환경·패키지·DB·프론트 패키지, 실제 OCR)을
**목록으로 보여주고 물어본 뒤** 설치하느라 몇 분 걸린다. Enter만 누르면 되고, 묻는 건 맨 앞에서 끝나니 그다음엔 자리를 비워도 된다.

---

## 매일: 실행

### 더블클릭 (제일 쉬움)
| Windows | Mac |
|---|---|
| `start-windows.bat` 더블클릭 | `start-mac.command` 더블클릭 |

창에서 어떻게 켤지 고른다 — 번호를 누르고 Enter (그냥 Enter = 1)
```
  1) 개인 로컬    — 이 PC에서만 접속 (개발·테스트용, 데이터: backend/data)
  2) 팀 공용 서버 — 폰·다른 PC에서도 접속 (이 PC를 켜두기, 데이터: server-data)
  3) 실제 OCR 설치 — 영수증 사진의 글자 인식 (지금: 설치 안 됨)
```
- **1번 개인 로컬**: 서버가 다 뜨면 **브라우저가 자동으로** http://127.0.0.1:5173 을 연다 (localhost:5173도 같음) → 화면 맨 위 **`DEV · 백엔드: API ok · DB ok`** 확인
- **2번 팀 공용 서버**: 보통 서버 노트북에서만 고른다 → 아래 "팀 공용 서버"
- **3번 실제 OCR 설치**: 사진의 글자를 실제로 읽는 PaddleOCR 설치 (이미 있으면 다시 확인). 끝나면 메뉴로 돌아온다 → 아래 "실제 OCR"
- 빠진 게 있으면(처음 실행, `git pull`로 패키지가 바뀜, 실제 OCR 없음) **켜기 전에 보여주고 물어본 뒤** 설치한다 (Enter = 예)
  - 처음인데 설치를 안 하면 켤 수 없어서 닫힌다. 업데이트만 안 하면 그대로 켜진다
  - 한/영 키가 한글이라 `ㅛ`·`ㅜ`가 써져도 예/아니요로 알아듣는다
- 이미 켜져 있을 때 또 실행해서 같은 번호를 고르면 브라우저만 다시 연다
- 실패하면 창이 `계속하려면 아무 키나 누르십시오`에서 멈춘다 → **그 위의 메시지**를 복사해서 공유
- **끄기: 그 검은 창(터미널)을 닫기**
- Mac에서 처음 더블클릭할 때 "확인되지 않은 개발자" 경고가 뜨면: 파일 우클릭 → 열기
- 번호를 안 묻고 바로 켜기: `start-windows.bat server` / `./start-mac.command server` (`dev`·`ocr`도 됨) — Windows 바로 가기 만드는 법은 아래 "팀 공용 서버"

### 터미널에서
```
npm start        # 더블클릭 → 1번과 같음 (필요하면 설치 → 실행 → 브라우저 열기)
npm run dev      # 실행만 (브라우저는 직접 열기)
```
- 백엔드 API 문서: http://localhost:8000/docs
- 코드를 저장하면 백엔드·프론트 둘 다 자동으로 반영됨
- 끄기: `Ctrl + C`
- 터미널에 `[api]`(백엔드)와 `[web]`(프론트) 로그가 같이 나온다

### Git으로 같이 작업하기
```
git pull                       # 작업 시작 전에 항상 (패키지가 바뀌었으면 다음 실행 때 자동 설치)
git add -A
git commit -m "무엇을 했는지"
git push                       # 거절되면 git pull 후 다시 push
```

---

## 명령 모음 (전부 프로젝트 맨 위 폴더에서)

| 명령 | 하는 일 |
|---|---|
| `npm start` | 필요하면 설치 → 백엔드 + 프론트 실행 → 브라우저 열기 (더블클릭 → 1번과 같음) |
| `npm run dev` | 백엔드 + 프론트 실행 |
| `npm run dev:host` | 폰에서도 접속 가능하게 실행 (아래 "폰에서 테스트") |
| `npm run serve` | 팀 공용 서버로 실행 (더블클릭 → 2번과 같음, 아래 "팀 공용 서버") |
| `npm test` | 백엔드 테스트 |
| `npm run test:scripts` | 실행 스크립트(`scripts/`) 테스트 — 설치 질문·OCR 판단 등 |
| `npm run setup:ocr` | 실제 OCR(PaddleOCR) 설치 — 더블클릭 → 3번과 같음 (아래 "실제 OCR") |
| `npm run ocr:eval` | OCR + 파싱 정확도 채점 (`dataset/` 사진 + 정답) |
| `npm run db:revision "add xxx"` | 모델 수정 후 마이그레이션 생성 → **생성된 파일 꼭 읽어보기** |
| `npm run db:upgrade` | 마이그레이션 적용 (`npm run dev`가 시작할 때 자동으로 함) |
| `npm run db:check` | 모델과 마이그레이션이 어긋났는지 검사 |
| `npm run gen:api` | 프론트 API 타입 갱신 (`npm run dev` 실행 중일 때) |
| `npm run build` / `npm run lint` | 프론트 빌드 / 린트 (PR 전에) |
| `npm run setup` | 설치만 따로 (더블클릭/`npm start`는 필요할 때 알아서 함) |

- **DB 내용 보기**: 무료 프로그램 [DB Browser for SQLite](https://sqlitebrowser.org)로 `backend/data/app.db` 열기
- **DB 초기화**: `npm run dev`를 끄고 `backend/data/` 안의 `app.db*` 파일을 지운 뒤 다시 `npm run dev`

---

## 폰에서 테스트 (카메라 촬영)

1. PC와 폰을 같은 와이파이에 연결
2. `npm run dev:host` → 터미널의 `Network: http://192.168.x.x:5173` 주소를 폰 브라우저로 열기
- Windows는 처음 실행할 때 방화벽 팝업에서 "개인 네트워크" 허용
- 학교 공용 와이파이는 기기끼리 접속이 막혀 있는 경우가 많음 → 핫스팟 사용
- 촬영은 이 상태로 되지만, PWA 설치·오프라인 기능은 HTTPS에서만 동작 → 필요해질 때 따로 준비
- 이건 개발 중 확인용. 여러 명이 **같은 데이터로 같이 쓰는 건** 아래 "팀 공용 서버"

---

## 팀 공용 서버 (노트북 한 대를 서버로)

여러 명이 같은 데이터를 쓰려면 PC 한 대(팀장 노트북)를 서버로 켜고, 다른 사람은 그 주소로 접속한다.
(1번 개인 로컬은 PC마다 데이터가 따로라서 같이 쓰는 용도가 아님)

| Windows | Mac | 터미널 |
|---|---|---|
| `start-windows.bat` 더블클릭 → **2** | `start-mac.command` 더블클릭 → **2** | `npm run serve` |

- 서버 PC(Windows)는 번호 없이 바로 켜지는 바로 가기를 두면 편하다:
  `start-windows.bat` 우클릭 → (Windows 11은 "추가 옵션 표시" →) 보내기 → 바탕 화면에 바로 가기 만들기 →
  바탕 화면의 바로 가기 우클릭 → 속성 → **대상** 맨 끝에 한 칸 띄고 `server` 추가 → 확인

1. 창에 뜨는 주소를 확인한다
   ```
   이 노트북:                  http://127.0.0.1:8080
   같은 와이파이의 PC·폰:      http://192.168.0.12:8080   (Wi-Fi)
   어디서나 접속 (고정 주소):  https://receipt.tail1234.ts.net                 ← 서버 PC에 Tailscale이 있을 때
   (없으면) 임시 주소:          https://단어-단어-단어-단어.trycloudflare.com   ← 켤 때마다 바뀜
   ```
2. 다른 PC·폰의 브라우저에서 주소를 열고 회원가입·로그인해서 쓴다. 폰은 촬영 버튼을 누르면 카메라가 바로 열림
   - **https 주소(고정 또는 임시)는 어디서나 된다** (같은 와이파이·다른 와이파이·LTE). 같은 와이파이 주소(http)는 예비용
3. 처음 켤 때 Windows 방화벽 창이 뜨면 **허용** (같은 와이파이 주소에 필요. https 주소는 방화벽과 상관없음)

**고정 주소 (Tailscale Funnel) — 서버 PC에서 처음 한 번만 설정**

서버를 다시 켜도 주소가 그대로라서 팀·동아리에 한 번만 알려주면 되고, 폰의 "홈 화면에 추가"·로그인도 유지된다.
**서버 PC에만** 설치하면 되고 접속하는 사람은 아무것도 설치하지 않는다. 무료(모든 요금제).
1. https://tailscale.com/download 에서 Tailscale 설치(설치할 때 관리자 권한 한 번) → Google·Microsoft·GitHub 계정 등으로 로그인
2. (권장) 주소에 들어갈 이름 정하기 — https://login.tailscale.com/admin/machines 에서 이 노트북 오른쪽 `…`
   - 이름 바꾸기(Edit machine name) → `receipt`처럼 짧게 → 주소가 `https://receipt.<tailnet 이름>.ts.net`
   - 키 만료 끄기(Disable key expiry) → 안 하면 180일마다 다시 로그인해야 함
   - `<tailnet 이름>`(예: `tail1234`)을 읽기 쉬운 이름으로 바꾸려면 DNS 탭의 Tailnet name. **처음에만** — 나중에 바꾸면 주소가 바뀜
3. 서버 실행(실행 파일 → **2**). 처음 한 번은 Funnel 허용 페이지가 브라우저로 열린다 → **허용(Enable)** →
   창에 `어디서나 접속 (고정 주소)`가 뜨면 끝. 처음 켠 직후엔 바깥에서 열리기까지 최대 10분 걸릴 수 있음
- 동작: 서버가 켜질 때 `tailscale funnel 8080`을 같이 띄우고 서버를 끄면 같이 꺼진다 → 서버가 꺼져 있는 동안엔 인터넷에 안 열림
- Tailscale이 설치돼 있으면 자동으로 고정 주소를 쓴다. 로그인이 풀렸거나 연결이 꺼져 있으면 창에 고치는 방법이 나온다 (그동안 같은 와이파이 접속은 됨)
- Mac 서버는 확인 안 함 (Tailscale 안내상 Mac은 설치 종류에 따라 Funnel이 안 될 수 있음)

**임시 주소 (Cloudflare) — 서버 PC에 Tailscale이 없을 때 자동**
- Cloudflare의 무료 터널(Quick Tunnel). 서버가 켜질 때 `cloudflared`를 같이 띄워서 주소를 받아옴 — 계정·설치 필요 없음
  (처음 한 번 공식 파일을 내려받아 `.tools/`에 둠. 버전 고정 + 체크섬 확인)
- **서버를 켤 때마다 주소가 바뀐다** → 켤 때마다 새 주소를 공유. 바뀌면 로그인·홈 화면 추가를 다시 해야 함
- 안 만들어지면 창에 이유가 나옴. 학교·회사 네트워크가 막는 경우가 있음 → 핫스팟으로 다시 켜기
- Cloudflare 안내상 "테스트·개발용, 가동 보장 없음"

**공통**
- 주소를 아는 사람은 누구나 로그인 화면까지는 들어올 수 있다. 데이터는 로그인 + 조직 초대 코드로 보호되고, 같은 계정으로 10분에 10번 틀리면 잠시 로그인이 막힘
- 고르기: `.env`의 `SERVER_TUNNEL` — 비우면 자동(Tailscale 있으면 고정, 없으면 임시) / `tailscale` 고정만 / `cloudflare` 임시만 / `off` 같은 와이파이 전용

- 하는 일: (필요하면 설치) → 화면 빌드 → DB 자동 백업 → DB 구조 업데이트 → 서버 실행. **끄기: 창 닫기**
- **데이터는 `server-data/` 폴더** (DB·영수증 사진·로그인 키). 개발용 `backend/data`와 따로라서 처음엔 회원가입부터. git에 안 올라감
- 1번 개인 로컬과 **동시에 켜도 됨** (실행 파일을 한 번 더 열어 1번) — 포트(개발 5173·8000 / 서버 8080)와 데이터가 다름
- 코드 업데이트: 서버 창 닫기 → `git pull` → 다시 실행 → 2 (화면 빌드·DB 업데이트는 자동)
- 창 맨 위에 `코드 버전`(커밋 번호)과 `.env`의 `인식(OCR) 설정`, 주소 아래에 실제 `인식(OCR)` 상태가 나온다 → 문제가 생기면 창을 맨 위부터 캡처해서 공유
- 백업: 켤 때마다 DB가 `server-data/backups/`에 자동 저장(최근 10개). 영수증 사진까지 보관하려면 서버를 끄고 `server-data` 폴더째 복사.
  되돌리기: 서버를 끄고 백업 파일을 `server-data/app.db`로 덮어쓴 뒤 다시 켜기
- 포트를 바꾸려면 `.env`의 `SERVER_PORT`

주의
- 노트북이 꺼지거나 절전·덮개 닫힘이면 아무도 못 씀 → 서버로 쓰는 동안은 절전 끄기
- 같은 와이파이 주소(http)는 암호화가 안 됨 → 카페·학교 같은 공용 와이파이에선 https 주소를 쓰는 게 안전
- 학교 와이파이는 기기끼리 막혀 있는 경우가 많음 → https 주소를 쓰거나 노트북 핫스팟에 연결
- 공용 서버에서는 API 문서(`/docs`)를 끈다 (개발 모드에서만 보임)

---

## 실제 OCR (PaddleOCR)

설치 전에는 **가짜 OCR(Mock)** — 어떤 사진을 올려도 고정 샘플이 채워진다. 화면·API 개발은 이걸로 충분.
실제 인식은 **더블클릭 실행 파일이 물어보고 설치**한다 (명령어를 칠 필요 없음)
- **2번 팀 공용 서버**: 실제 OCR이 없으면 켤 때마다 물어본다 (서버는 실제 인식이 핵심)
- **1번 개인 로컬**: 처음 한 번만 물어본다. `아니요`면 기억해서 다시 안 물음 (`.tools/ocr-skip.txt` — 지우면 다시 물어봄)
- 언제든: 메뉴 **3번** (터미널은 `npm run setup:ocr`)
- 하는 일: OCR 패키지 설치(약 300MB, 몇 분) → 모델 파일 받기(약 25MB, `.tools/paddlex` — Windows에서 경로에 한글이 있으면 `%LOCALAPPDATA%\receipt-settlement\paddlex`) → 시험 이미지로 자가 진단 → `.env`의 `OCR_ENGINE`을 `paddle`로 변경
- 되는 PC: **Windows(64비트) / Apple Silicon Mac**, Python 3.12·3.13. Intel Mac·ARM 윈도우는 설치 파일이 없어서 Mock으로 개발 (메뉴에 `이 PC는 지원 안 됨`)
- Windows는 **Microsoft Visual C++ 재배포 가능 패키지(x64)** 가 있어야 한다 (PaddleOCR 일부가 이 패키지의 DLL을 씀).
  없으면 **물어보고 Microsoft 공식 파일을 받아 설치**한다 → 관리자 확인 창(사용자 계정 컨트롤)에서 `예` 한 번.
  받은 파일의 Microsoft 서명을 확인한 뒤에만 실행. 직접 설치하려면 https://aka.ms/vc14/vc_redist.x64.exe
- 설치에 실패해도 실행은 계속된다 (Enter를 누르면 OCR 없이 켜짐) → 실패 메시지를 캡처해서 공유
- 서버를 켜면 창에 `인식(OCR): 실제 OCR(PaddleOCR) 사용 중`이 뜬다 (개발 화면은 맨 위 표시줄에 OCR 상태)
- `.env`에 `OCR_ENGINE=paddle`만 적어둬도 더블클릭 실행(1번·2번 모두)이 물어보고 설치한다
- 끄기: `.env`의 `OCR_ENGINE=mock`
- 속도: 한 장에 약 2~5초 (2코어 테스트 PC 기준. 노트북은 보통 더 빠름). 여러 명이 동시에 올리면 한 장씩 차례로 처리
- 인식에 실패해도(모델 오류 등) 업로드는 되고 "직접 입력"으로 처리된다

**정확도 측정** — `dataset/images`에 사진, `dataset/labels`에 정답 JSON(형식: `dataset/README.md`)을 넣고
```
npm run ocr:eval            # 가게명·결제일시·합계·품목 정답률
npm run ocr:eval -- -v      # 틀린 항목의 정답/인식 값까지
npm run ocr:eval -- --refresh   # 전처리·엔진 설정을 바꿨을 때 (OCR부터 다시)
```
- 처음엔 사진마다 OCR을 돌리고 결과를 `dataset/ocr-cache/`에 저장 → 파서만 고쳤으면 다음부터 몇 초 만에 다시 채점 (OCR 설치 없는 PC에서도 가능)
- 파서·전처리를 바꾸면 **바꾸기 전/후 점수를 비교**해서 좋아질 때만 반영

---

## 폴더 구조

```
.
├── start-windows.bat         더블클릭 실행 (Windows) — 1) 개인 로컬 / 2) 팀 공용 서버 / 3) 실제 OCR 설치 고르기
├── start-mac.command         더블클릭 실행 (Mac) — 위와 같음
├── server-data/              공용 서버의 DB·영수증 사진·백업 (git 제외, 서버 PC에만 생김)
├── .tools/                   자동으로 내려받는 도구·모델 — Node.js·Python(없을 때), cloudflared, PaddleOCR 모델 (git 제외)
├── package.json              실행 명령 모음 (npm start / dev / test ...)
├── docs/                     PROJECT.md(범위·규칙·모델), DECISIONS.md(설계 결정과 이유)
├── scripts/                  위 명령이 부르는 실행 스크립트 + 정확도 측정 등 유틸
├── .env.example              환경변수 견본 (setup이 .env로 복사, .env는 커밋 금지)
├── backend/
│   ├── requirements*.txt     파이썬 패키지 (버전 고정)
│   ├── data/                 SQLite DB 파일 (git 제외)
│   ├── storage/              업로드 이미지 (git 제외)
│   ├── app/
│   │   ├── main.py           FastAPI 앱
│   │   ├── web.py            공용 서버 모드에서 빌드된 화면을 같이 내보내기
│   │   ├── ops/              운영 도구 — DB 백업, 정확도 측정(evaluate.py)
│   │   ├── core/             설정(config.py), 시간대(timezone.py)
│   │   ├── api/              라우터 — v1/*.py (auth, orgs, categories, expenses, settlement, reports), deps.py(권한) (이성민)
│   │   ├── schemas/          API 요청·응답 스키마 (바뀌면 프론트 gen:api)          (이성민)
│   │   ├── receipts/         영수증 접수: 이미지 검증·저장, 카드번호 마스킹, OCR 호출, 중복 감지 (이성민)
│   │   ├── db/               Base, 세션, 커스텀 타입, migrations/ (Alembic)     (김도현)
│   │   ├── models/           도메인 모델 9개                                      (김도현)
│   │   ├── ocr/              엔진 인터페이스, Mock·PaddleOCR 엔진, 전처리, 자가 진단 (김도현)
│   │   ├── parsing/          ReceiptFields 스키마 + parse() (규칙 기반), 행 묶기    (이성민)
│   │   ├── classify/         품목 → 계정과목 자동 분류·학습 (4단계), 기본 계정과목  (이성민)
│   │   ├── settlement/       정산 엔진: 환급 집계·예산 잔액 (5단계)                (이성민)
│   │   └── reports/          기간별 리포트·엑셀 (6단계)                            (이성민)
│   └── tests/
├── frontend/                 React PWA                                              (신율겸)
│   └── src/
│       ├── router.tsx        화면 경로 목록
│       ├── api/              client.ts(타입 있는 fetch), schema.d.ts(자동 생성), 기능별 훅
│       ├── lib/format.ts     금액·한국시간 표시, 정수 입력 변환
│       ├── layouts/  pages/  components/  hooks/
└── dataset/                  테스트 영수증 + 정답 라벨 (형식: dataset/README.md)
```

---

## 팀원별 시작 지점

### 이성민 — 백엔드 API · 파싱 · 분류 · 정산
- `backend/app/api/v1/` — 1·2단계 완료. 조직 안 API는 `api/deps.py`의 `CurrentMembership`(멤버 아니면 404) / `require_roles(...)`(역할 아니면 403)를 반드시 거친다
- `backend/app/parsing/parser.py` — 실제 PaddleOCR 출력으로 보강함. 실제 영수증 데이터가 모이면 `npm run ocr:eval -- -v`로 틀린 곳을 보고 규칙 수정 → 점수가 오를 때만 반영. 고친 사례는 `tests/fixtures/paddle/`처럼 샘플로 남겨 회귀 테스트
- `classify/` — 4단계 완료: 업로드 때 품목 자동 분류(`receipts/intake.py`), 제출 때 고친 품목 학습. 기본 키워드는 `classify/defaults.py` — 실제 영수증에서 미분류로 남는 품목을 보고 추가 (`tests/test_classify.py`에 사례도 같이). `settlement/` — 5단계 완료: 계산은 `settlement/engine.py`(순수 함수, `tests/test_settlement_engine.py`), API는 `api/v1/settlement.py`·`expenses.py`(승인·반려·환급). 규칙을 바꾸면 테스트부터. `reports/` — 6단계: 기간별 리포트 계산(`summary.py`)·엑셀(`excel.py`), 중복 감지는 `receipts/duplicates.py`·`fingerprint.py`

### 김도현 — DB · OCR · 데이터셋
- **먼저 실제 OCR 설치** (더블클릭 → 3번 또는 `npm run setup:ocr`, 위 "실제 OCR"). 엔진은 `backend/app/ocr/paddle.py`(설정 근거 주석), 전처리는 `preprocess.py`
  - 버전은 `backend/requirements-ocr.txt`에 고정 (paddlepaddle 3.3.1 / paddleocr 3.7.0). 올리려면 옵션·결과 모양을 다시 확인하고 점수 비교
- **지금 제일 중요한 일: 실제 영수증 데이터** — 지금 점수는 직접 만든 시험 영수증 기준이라 실제 정확도는 아직 모름
  - 업종 섞어서 20~30장 + 정답 라벨 → `npm run ocr:eval` 로 첫 점수 (형식·팁: `dataset/README.md`)
  - 그다음 전처리 후보(바랜 감열지 대비 보정, 그림자 보정, 영수증 영역 자르기 — `preprocess.py` 주석)를 하나씩 넣어보고 점수가 오를 때만 반영
- `backend/app/models/` — 모델 수정하면 `npm run db:revision "설명"` → 생성 파일 검토 → `npm run db:check`

### 신율겸 — 프론트 PWA
- 동작하는 화면: 로그인, 조직 선택, 홈(`HomePage`), 지출 목록(상태별 거르기), 영수증 찍기(→ 인식 중 스캔 화면), 지출 확인·수정(`ExpenseDetailPage` + `components/ExpenseForm.tsx`, 계정 고르기 시트·제출 완료 화면), 설정(초대 코드·계정과목·구성원 역할). 정산(돌려줄 돈·보냈어요·예산·예산 기간 — `SettlementPage`), 승인·반려·되돌리기 버튼(`components/ExpenseActions.tsx`)과 처리 기록(`HistoryList`)
- 디자인 기준: `docs/DECISIONS.md`의 "화면 디자인". 색·모양·모션은 `frontend/src/index.css` 맨 위 변수(`:root`)만 바꾸면 전체 반영
- 공통 부품: `components/` — `Icon`(선 아이콘), `BottomSheet`, `SegmentedTabs`, `ExpenseRow`, `CategoryTile`, `NumberInput`(쉼표 표시), `TopBar` / 알림·확인 창: `useFeedback()`(`feedback/`) / 순서대로 떠오르기: `className="anim-rise" style={stagger(n)}`
- `frontend/vite.config.ts` — PWA 앱 이름·색, `frontend/public/` 아이콘 교체
- API 호출은 `src/api/client.ts`의 `api.GET/POST(...)` + `unwrap()` + TanStack Query 훅 (`src/api/expenses.ts`가 예시). 로그인 토큰은 자동으로 붙고, 401이면 로그인 화면으로 이동
- 백엔드 API가 바뀌면 `npm run gen:api` (백엔드 켜둔 상태) → `src/api/schema.d.ts` 갱신

---

## 팀 규칙 (요약)

- `OcrRawResult`(`app/ocr/schemas.py`) / `ReceiptFields`(`app/parsing/schemas.py`)는 **합의 없이 변경 금지**
- 금액·수량은 `int`만, 시간은 시간대 있는 값만 저장 → 어기면 DB 저장 단계에서 에러가 나게 해둠 (`app/db/types.py`)
- API는 전부 `/api/v1` 아래, 프론트 타입은 `npm run gen:api`로 생성 (손으로 타입 쓰지 않기)
- `.env` 커밋 금지 — 새 설정값을 추가하면 `.env.example`에도 추가
- 마이그레이션을 두 사람이 동시에 만들면 갈래가 2개가 됨 → 만들기 전에 pull, 생기면 `backend/.venv` 파이썬으로 `alembic merge heads`

---

## PostgreSQL로 바꾸려면 (필요할 때만)

1. `backend/.venv` 파이썬으로 `pip install "psycopg[binary]"`
2. `.env`의 `DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/dbname`
3. `npm run db:upgrade`

같은 마이그레이션·테스트가 PostgreSQL 16에서도 통과하는 것을 확인해뒀다.

---

## 문제 해결

| 증상 | 해결 |
|---|---|
| `npm : 이 시스템에서 스크립트를 실행할 수 없으므로...` | 위 설치 3번 (`Set-ExecutionPolicy ...`) |
| 실행 창에 `Download it now? [Y/n]` | Node.js가 없어서 받을지 묻는 것 (.bat이라 영어). Enter나 `Y` → 받기, `N` → 그만 |
| 실행 창에 `Could not download Node.js` / `휴대용 Python을 설치하지 못했어요` | 인터넷 연결 확인 후 다시 실행. 계속 안 되면 nodejs.org(24 LTS)·python.org(3.13)에서 직접 설치하고 **터미널을 새로 연 뒤** 다시 실행 |
| 실행 창에 `curl.exe or tar.exe is missing` | Windows 10 1803 이전 버전. nodejs.org에서 Node.js 24 LTS를 직접 설치 |
| setup에서 `Node.js ... 22.22 이상이 필요합니다` | 터미널에서 직접 실행한 경우. 더블클릭 실행 파일을 쓰거나 nodejs.org에서 24 LTS 설치 |
| `npm run dev`에서 `먼저 npm run setup 을 실행하세요` | 말 그대로 setup부터 |
| `포트 8000/5173를 이미 다른 프로그램이 쓰고 있어요` | 다른 창에 서버가 켜져 있음 → 그 창을 닫고 다시 실행. 켜둔 창이 없으면 PC 재시작 |
| `Windows가 포트 ...를 예약해둬서 쓸 수 없어요` | Docker·WSL 설치 후 생기는 문제. 관리자 PowerShell에서 `net stop winnat` → `net start winnat` 후 다시 실행 |
| (Windows) 실행 창 안을 클릭했더니 서버가 멈춘 것 같음 | 창이 '선택 모드'로 바뀐 것 → `Esc`를 누르면 다시 진행 |
| 화면 위 표시줄이 `연결 실패` | 터미널의 `[api]` 로그에 에러가 있는지 확인 |
| 다른 PC·폰에서 공용 서버 주소가 안 열림 | ① 같은 와이파이인지 ② 서버 창이 켜져 있는지 ③ Windows 보안 → 방화벽 및 네트워크 보호 → 방화벽에서 앱 허용 → `python.exe`의 '개인' 체크 ④ 설정 → 네트워크 및 인터넷 → Wi-Fi에서 네트워크 프로필을 '개인'으로 ⑤ 학교 와이파이면 노트북 핫스팟으로 |
| `Microsoft Visual C++ 재배포 가능 패키지(x64)가 없어서` 또는 `DLL load failed while importing _pyclipper` | start 파일 → 3번 (물어보면 `예` → 관리자 확인 창 `예`). 거기서도 실패하면 https://aka.ms/vc14/vc_redist.x64.exe 받아서 설치 → 다시 3번 (패키지는 다시 안 받고 자가 진단만 함) |
| 실제 OCR 자가 진단에서 `parse_error.101 ... attempting to parse an empty input` | 프로젝트 경로에 한글(예: `OneDrive\바탕 화면`)이 있어서 Paddle이 모델 파일을 못 읽은 것. 최신 코드는 모델을 영문 경로(`%LOCALAPPDATA%\receipt-settlement\paddlex`)에 받음 → 코드를 새로 받고 start 파일 → 3번. 또는 폴더를 통째로 `C:\dev`로 옮기기 |
| 실행 창에 `[주의] 프로젝트 폴더 위치` | OneDrive 안이거나 경로에 한글이 있음 → 창을 모두 닫고 폴더를 통째로 `C:\dev` 같은 곳으로 옮기기 (DB·`.env`는 같이 옮겨짐. 휴대용 Python을 쓰던 PC는 파이썬 환경이 깨져서 켤 때 다시 설치할지 물어봄 → `예`) |
| `이 PC는 지원 안 됨` / `이 컴퓨터용 PaddleOCR 설치 파일이 없어요` | Intel Mac·ARM 윈도우. 이 PC는 `OCR_ENGINE=mock`으로 개발하고 실제 인식은 공용 서버 PC에서 |
| 사진을 올려도 `행복마트 테스트점` 같은 고정 내용만 채워짐 | 가짜 OCR(Mock) 상태. 서버 창의 `인식(OCR):` 줄이나 브라우저로 `http://127.0.0.1:8080/api/v1/health`의 `ocr` 값 확인 → `mock`이면 서버 창을 닫고 start 파일 → 3번 |
| 서버 창에 `실제 OCR을 켜지 못했어요` / `설치가 안 돼 있어요` | 위쪽 메시지(Traceback) 확인 → 서버 창을 닫고 start 파일 → 3번 다시. 그동안 업로드는 되고 직접 입력으로 처리됨 |
| 개인 로컬(1번)에서 실제 OCR을 안 물어봄 | 전에 `아니요`라고 답해서 기억한 것 → start 파일 → 3번 (또는 `.tools/ocr-skip.txt` 지우기) |
| 인식 결과가 엉뚱함 | 사진 문제(흐림·그림자·일부만 찍힘)인지 먼저 확인. 같은 사진을 `dataset/`에 정답과 함께 넣어 `npm run ocr:eval -- -v`로 공유 |
| 공용 서버 창에 `외부 접속 주소를 만들지 못했어요` | 인터넷 연결 확인. 학교·회사 네트워크가 터널을 막는 경우가 있음 → 핫스팟으로 서버를 다시 켜기. 같은 와이파이 주소는 그대로 됨 |
| https 주소가 `연결할 수 없음`/에러 | 서버 창이 꺼졌거나 다시 켜서 주소가 바뀐 것 → 서버 창에 뜬 최신 주소로 접속 |
| `로그인 실패가 너무 많아요` | 같은 계정으로 10분에 10번 틀려서 잠시 막힌 것 → 메시지의 시간만큼 기다리기 (서버를 다시 켜도 풀림) |
| 공용 서버 화면이 예전 그대로 | 서버 창을 닫고 다시 켜기 (켤 때마다 화면을 새로 빌드함). 그래도 같으면 브라우저 새로고침 |
| `database is locked` | DB Browser for SQLite에서 저장 안 한 변경이 있으면 생김 → 저장하거나 닫기 |
| `git push`가 `rejected`로 거절됨 | 그 사이 팀원이 먼저 올린 것 → `git pull` 후 다시 `git push` |
| git에서 손대지 않은 파일이 통째로 바뀐 것으로 보임 | 줄바꿈(CRLF/LF) 차이. `git add --renormalize .` 한 번 실행 |
