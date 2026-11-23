// 더블클릭 실행 파일(start-windows.bat / start-mac.command)이 부르는 첫 화면: 어떻게 켤지 묻고 실행한다
//   1) 개인 로컬    → launch.mjs (= npm start)     이 PC에서만 접속, 데이터는 backend/data
//   2) 팀 공용 서버 → serve.mjs  (= npm run serve) 폰·다른 PC에서도 접속, 데이터는 server-data
//   3) 실제 OCR 설치 → prepare.mjs installOcrFromMenu (= npm run setup:ocr) 끝나면 메뉴로 돌아옴
//   빠진 게 있으면(처음 실행 등) 1·2번이 켜기 전에 보여주고 물어본다 (prepare.mjs)
// 묻지 않고 바로 켜기: start-windows.bat server  /  ./start-mac.command server  (dev·ocr 도 됨)
//   → Windows 바로 가기의 '대상' 끝에 server 를 붙여두면 더블클릭 한 번으로 서버가 켜진다
// .bat 파일은 영어만 쓸 수 있어서(cmd.exe가 OS 인코딩으로 읽음) 한글 메뉴는 여기서 출력한다
import readline from 'node:readline'
import { waitForEnter } from './ask.mjs'
import { isWindows, ocrEngineSetting, ocrInstallState } from './lib.mjs'
import { installOcrFromMenu } from './prepare.mjs'

const MODES = {
  dev: { script: './launch.mjs', title: '영수증 정산 - 개인 로컬' },
  server: { script: './serve.mjs', title: '영수증 정산 - 팀 공용 서버' },
  ocr: { title: '영수증 정산 - 실제 OCR 설치' },
}
// 실행 인자·메뉴 입력으로 받는 이름
const NAMES = {
  1: 'dev',
  dev: 'dev',
  local: 'dev',
  2: 'server',
  server: 'server',
  serve: 'server',
  3: 'ocr',
  ocr: 'ocr',
}

/** 메뉴 3번 옆에 붙이는 지금 상태 */
function ocrMenuStatus() {
  const state = ocrInstallState()
  if (state === 'unsupported') return '이 PC는 지원 안 됨'
  if (state === 'missing') return '설치 안 됨'
  if (state === 'outdated') return '업데이트 필요'
  return ocrEngineSetting() === 'paddle' ? '설치됨 · 사용 중' : '설치됨 · 꺼져 있음(mock) → 고르면 켬'
}

/** '2', ' Server ', '２'(전각) → 'server'. 모르는 값이면 undefined */
function modeFrom(text) {
  const key = text.normalize('NFKC').trim().toLowerCase()
  return Object.hasOwn(NAMES, key) ? NAMES[key] : undefined
}

function askMode() {
  console.log('\n=== 영수증 정산 ===')
  console.log('어떻게 켤까요?')
  console.log('  1) 개인 로컬    — 이 PC에서만 접속 (개발·테스트용, 데이터: backend/data)')
  console.log('  2) 팀 공용 서버 — 폰·다른 PC에서도 접속 (이 PC를 켜두기, 데이터: server-data)')
  console.log(`  3) 실제 OCR 설치 — 영수증 사진의 글자 인식 (지금: ${ocrMenuStatus()})`)
  console.log('번호를 누르고 Enter (그냥 Enter = 1)')

  const terminal = Boolean(process.stdin.isTTY && process.stdout.isTTY)
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal })
  return new Promise((resolve) => {
    let done = false
    rl.on('line', (line) => {
      const mode = line.trim() === '' ? 'dev' : modeFrom(line)
      if (!mode) {
        console.log('1, 2, 3 중에 입력하세요.')
        rl.prompt()
        return
      }
      done = true
      rl.close() // 입력 모드를 원래대로 → 이후 Ctrl+C로 서버를 끌 수 있게
      resolve(mode)
    })
    // 메뉴에서 Ctrl+C: 아무것도 켜지 않고 닫기 (실행 파일이 에러 화면에서 멈추지 않게 정상 종료)
    rl.on('SIGINT', () => {
      done = true
      rl.close()
      console.log('\n취소했어요.')
      process.exit(0)
    })
    // 입력이 끝남(파이프·Ctrl+D 등) → 기본값
    rl.on('close', () => {
      if (done) return
      console.log('\n(입력이 없어서 1번 개인 로컬로 켭니다)')
      resolve('dev')
    })
    rl.setPrompt('> ')
    rl.prompt()
  })
}

/** 창 제목 — 개인 로컬과 서버를 동시에 켰을 때 작업 표시줄·탭에서 구분되게 */
function setWindowTitle(title) {
  if (isWindows) {
    process.title = title // Windows는 콘솔 창 제목이 바뀜
  } else if (process.stdout.isTTY) {
    process.stdout.write(`\x1b]0;${title}\x07`) // Mac 터미널 창 제목
  }
}

const arg = process.argv[2]
let mode = arg ? modeFrom(arg) : undefined
if (arg && !mode) {
  console.log(`\n[주의] 모르는 실행 옵션 "${arg}" → dev(개인 로컬)·server(팀 공용 서버)·ocr(실제 OCR 설치)만 돼요.`)
}

if (mode === 'ocr') {
  // 실행 인자로 바로 고른 경우: 설치하고 끝
  setWindowTitle(MODES.ocr.title)
  const ok = await installOcrFromMenu()
  if (ok) await waitForEnter('\n실제 OCR 준비 완료. Enter를 누르면 창이 닫혀요 ')
  process.exit(ok ? 0 : 1)
}
// 메뉴에서 3번: 설치하고 메뉴로 돌아와서 1·2번 중 고르게
while (!mode) {
  const picked = await askMode()
  if (picked !== 'ocr') {
    mode = picked
    break
  }
  setWindowTitle(MODES.ocr.title)
  if (await installOcrFromMenu()) {
    console.log('\n실제 OCR 준비 완료 → 이제 1번이나 2번으로 켜면 사진의 글자를 실제로 읽어요.')
  }
}

setWindowTitle(MODES[mode].title)
await import(MODES[mode].script)
