# scripts

## 실행 스크립트 (건드릴 일 거의 없음)
루트의 `npm run ...` 명령이 부르는 파일들. Windows/Mac 경로 차이를 여기서 처리한다.

| 파일 | 하는 일 |
|---|---|
| `start.mjs` | 더블클릭 실행(`start-windows.bat`/`start-mac.command`)의 첫 화면 — 1) 개인 로컬 / 2) 팀 공용 서버 / 3) 실제 OCR 설치를 묻고 실행 |
| `prepare.mjs` | 켜기 전에 빠진 것(setup·실제 OCR·VC++)을 보여주고 물어본 뒤 설치 — 1·2번 공통, 3번도 여기 |
| `ask.mjs` | 실행 창 예/아니요 입력 (Enter = 예, 한/영 키가 한글일 때 ㅛ·ㅜ도) |
| `launch.mjs` | 개인 로컬 (메뉴 1번, `npm start`) — 빠진 것 묻고 설치 → dev → 브라우저 열기 |
| `serve.mjs` | 팀 공용 서버 (메뉴 2번, `npm run serve`) — 빠진 것 묻고 설치 → 화면 빌드 → DB 백업·업데이트 → 0.0.0.0:8080 + 외부 접속 주소 |
| `tailscale.mjs` | 외부 접속 고정 주소 (Tailscale Funnel) — 서버 PC에 Tailscale이 있을 때 |
| `tunnel.mjs` | 외부 접속 임시 주소 (Cloudflare Quick Tunnel) — Tailscale이 없을 때, 켤 때마다 바뀜 |
| `setup.mjs` | `npm run setup` — .env, 파이썬 가상환경·패키지, DB 생성, npm 패키지 |
| `setup-ocr.mjs` | `npm run setup:ocr` (메뉴 3번) — 실제 OCR 패키지 설치 → 모델 받기 → 자가 진단 → `.env`를 paddle로 |
| `bootstrap/` | 설치 도우미 — `ensure-node.cmd`·`.sh`(Node.js 없으면 묻고 휴대용으로), `python.mjs`(Python 고르기·휴대용), `vcredist.mjs`(Windows VC++ 재배포 패키지) |
| `dev.mjs` | `npm run dev` — 아래 두 개를 터미널 하나에서 같이 실행 |
| `backend.mjs` | 마이그레이션 적용 후 FastAPI 실행 (자동 재시작) |
| `frontend.mjs` | Vite 개발 서버 |
| `py.mjs` | `backend/.venv` 파이썬으로 명령 실행 (`npm test`, `npm run db:*`) |
| `lib.mjs` | 위 파일들이 같이 쓰는 도우미 (설치 상태 확인 포함) |
| `tests/` | `npm run test:scripts` — 위 스크립트의 순수 로직 테스트 (node:test) |

## 유틸 (7단계 정확도 측정 등)
`dataset/` 정답 라벨과 OCR+파싱 결과를 비교하는 파이썬 스크립트는 여기에 둔다.
백엔드 코드(`app.ocr`, `app.parsing` 등)를 쓰려면 스크립트 맨 위에 아래 두 줄을 넣고, 백엔드 가상환경 파이썬으로 실행한다.

```python
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
```

```bash
# Windows
backend\.venv\Scripts\python scripts\측정스크립트.py
# Mac
backend/.venv/bin/python scripts/측정스크립트.py
```
