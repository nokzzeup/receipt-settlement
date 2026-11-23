// 실행 창에서 예/아니요 묻기 — 빠진 것을 설치하기 전에 (prepare.mjs, setup-ocr.mjs)
// - Enter = 기본값 ([Y/n]이면 예)
// - 한/영 키가 한글인 채로 누르면 y·n이 ㅛ·ㅜ로 들어감 → 그것도 받는다 (ㅇ/ㄴ, 예/아니요도)
// - 입력 창이 아니면(파이프·자동 실행) 묻지 않고 정해둔 값으로 답하고, 무엇을 골랐는지 한 줄 남긴다
// - Ctrl+C = 아무것도 안 하고 끝내기 (실행 파일이 에러 화면에서 멈추지 않게 정상 종료)
import readline from 'node:readline'

/** 한/영 전각 글자(Ｙ)·한글 자모의 코드 차이를 없앤 비교용 값 */
const normalize = (text) => text.normalize('NFKC').trim().toLowerCase()

const YES = new Set(['y', 'yes', 'ㅛ', 'ㅇ', 'ㅇㅇ', '예', '네', '응'].map(normalize))
const NO = new Set(['n', 'no', 'ㅜ', 'ㄴ', 'ㄴㄴ', '아니', '아니요'].map(normalize))

/** 입력 한 줄 → true(예) / false(아니요) / null(빈 입력이거나 모르는 값) */
export function parseYesNo(text) {
  const key = normalize(text)
  if (YES.has(key)) return true
  if (NO.has(key)) return false
  return null
}

function openPrompt() {
  const terminal = Boolean(process.stdin.isTTY && process.stdout.isTTY)
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal })
  rl.on('SIGINT', () => {
    rl.close()
    console.log('\n취소했어요.')
    process.exit(0)
  })
  return rl
}

/** 한 줄 읽기. 입력이 끝나면(Ctrl+D 등) null */
function readLine(rl, prompt) {
  return new Promise((resolve) => {
    const onClose = () => resolve(null)
    rl.once('close', onClose)
    rl.question(prompt, (line) => {
      rl.off('close', onClose)
      resolve(line)
    })
  })
}

/**
 * 예/아니요 질문. 답: true(예) / false(아니요)
 * - defaultYes: 그냥 Enter를 눌렀을 때의 답
 * - unattended: 사람이 답할 수 없을 때(입력 창이 아님·입력이 끝남)의 답. 기본은 defaultYes
 */
export async function askYesNo(question, { defaultYes = true, unattended = defaultYes } = {}) {
  const hint = defaultYes ? '[Y/n]' : '[y/N]'
  if (!process.stdin.isTTY) {
    console.log(`${question} ${hint} → ${unattended ? '예' : '아니요'} (입력 창이 아니라서 자동으로 골랐어요)`)
    return unattended
  }
  const rl = openPrompt()
  try {
    for (;;) {
      const line = await readLine(rl, `${question} ${hint} `)
      if (line === null) return unattended
      if (line.trim() === '') return defaultYes
      const answer = parseYesNo(line)
      if (answer !== null) return answer
      console.log('y(예) 또는 n(아니요)으로 답해주세요. 한글이 써지면 한/영 키를 누르고 다시 입력하세요.')
    }
  } finally {
    rl.close() // 입력 모드를 원래대로 → 이후 Ctrl+C로 서버를 끌 수 있게
  }
}

/** Enter를 누를 때까지 기다린다 (에러 메시지를 읽을 시간). 입력 창이 아니면 바로 넘어감 */
export async function waitForEnter(message) {
  if (!process.stdin.isTTY) return
  const rl = openPrompt()
  try {
    await readLine(rl, message)
  } finally {
    rl.close()
  }
}
