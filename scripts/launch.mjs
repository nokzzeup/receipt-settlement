// 개인 로컬 실행: 더블클릭 실행 파일(start-windows.bat / start-mac.command)에서 1번, `npm start`
// 1) 이미 실행 중이면 브라우저만 연다
// 2) 포트가 막혀 있으면(다른 창에 서버가 켜져 있는 등) 이유를 알려주고 멈춘다
// 3) 빠진 게 있으면(처음 실행, git pull로 패키지가 바뀜, 실제 OCR 없음) 보여주고 물어본 뒤 설치 (prepare.mjs)
// 4) 백엔드 + 프론트를 띄우고, 둘 다 응답하면 브라우저를 연다
import path from 'node:path'
import {
  APP_URL,
  ROOT,
  checkOcrStatus,
  ensurePortsFree,
  isAppRunning,
  openBrowser,
  printProjectLocationWarnings,
  runForeground,
  startupSummary,
} from './lib.mjs'
import { prepareToRun } from './prepare.mjs'

const SCRIPTS = path.join(ROOT, 'scripts')
const READY_TIMEOUT_MS = 120_000

function failWithHint(code) {
  console.error('\n[실행 실패] 위 메시지(특히 [오류]·[api]·[web]로 시작하는 줄)를 복사해서 보내주세요.\n')
  process.exit(code || 1)
}

console.log('\n=== 영수증 정산 개발 서버 ===')
console.log(startupSummary())
printProjectLocationWarnings()

if (await isAppRunning()) {
  console.log(`이미 실행 중이라 브라우저만 엽니다: ${APP_URL}`)
  openBrowser(APP_URL)
  process.exit(0)
}

await ensurePortsFree()
await prepareToRun('dev')

// Ctrl+C로 끈 경우엔 정상 종료로 처리 (실행 파일이 에러 화면에서 멈추지 않게)
let stoppedByUser = false
process.on('SIGINT', () => {
  stoppedByUser = true
})

runForeground(process.execPath, [path.join(SCRIPTS, 'dev.mjs')], { cwd: ROOT }, (code) => {
  if (stoppedByUser || code === 0) process.exit(0)
  failWithHint(code)
})

const startedAt = Date.now()
let ready = false
while (Date.now() - startedAt < READY_TIMEOUT_MS) {
  await new Promise((resolve) => setTimeout(resolve, 700))
  if (await isAppRunning()) {
    ready = true
    break
  }
}
if (ready) {
  openBrowser(APP_URL)
  const ocr = await checkOcrStatus(APP_URL)
  console.log(`\n>>> 준비 완료: ${APP_URL} 을 브라우저로 열었어요. 끄려면 이 창을 닫으세요 (또는 Ctrl+C).`)
  console.log(`    인식(OCR): ${ocr.text}\n`)
} else {
  console.log('\n[주의] 2분이 지나도 서버가 응답하지 않아요. 위 [api]·[web] 로그에 에러가 있으면 복사해서 보내주세요.\n')
}
