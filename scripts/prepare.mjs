// 실행 전 준비 — 빠진 게 있으면 보여주고 물어본 뒤 설치한다 (메뉴 1번 launch.mjs · 2번 serve.mjs · 3번 start.mjs)
//
// 1) 묻기: 맨 앞에 몰아서 → 설치하는 동안 자리를 비워도 됨
//    - 기본 준비(setup): Python(없으면 휴대용)·백엔드/화면 패키지·.env·DB
//    - 실제 OCR(PaddleOCR): decideOcr 표대로 — 팀 서버는 없으면 매번, 개인 로컬은 한 번(아니요면 기억)
//    - (Windows, 실제 OCR을 설치할 때) Visual C++ 재배포 가능 패키지
// 2) 설치: VC++(관리자 확인 창이 떠서 사람이 있을 때 먼저) → setup → setup:ocr
//    - 처음인데 설치를 거절하면 켤 수 없어서 끝냄 / 업데이트만 거절하면 그대로 켬
//    - 실제 OCR 설치가 실패해도 실행은 계속 (Enter를 눌러야 넘어가게 해서 에러를 놓치지 않게)
// 입력 창이 아니면(자동 실행) 예전과 같게: setup은 하고, 실제 OCR은 .env가 paddle일 때만, VC++는 안 함
import { spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { askYesNo, waitForEnter } from './ask.mjs'
import { PORTABLE_PYTHON_VERSION, findSystemPython, hasPortablePython } from './bootstrap/python.mjs'
import { VC_REDIST_URL, installVcRuntime, missingVcRuntimeDlls } from './bootstrap/vcredist.mjs'
import { OCR_SKIP_FILE, ROOT, VENV_PYTHON, ocrEngineSetting, ocrInstallState, setupState } from './lib.mjs'

const SCRIPTS = path.join(ROOT, 'scripts')
const OCR_SIZE = '약 300MB + 모델 약 25MB를 받아서 몇 분 더 걸려요'

/**
 * 실제 OCR 설치를 물어볼지 정한다 (순수 함수 — scripts/tests/prepare.test.mjs 의 표)
 * - mode: dev(1번 개인 로컬) | server(2번 팀 공용 서버)
 * - state: ocrInstallState() — unsupported | installed | outdated | missing
 * - setting: .env 의 OCR_ENGINE (mock | paddle)
 * - skipped: 개인 로컬에서 "아니요"라고 한 적 있음 (OCR_SKIP_FILE)
 * 결과 ask: null(안 물음) | install | update. remember: 아니요면 기억. notice: unsupported(이 PC는 못 씀 안내)
 */
export function decideOcr({ mode, state, setting, skipped }) {
  if (state === 'unsupported') return setting === 'paddle' ? { ask: null, notice: 'unsupported' } : { ask: null }
  if (state === 'installed') return { ask: null } // mock이면 설치해두고 일부러 끈 것
  if (state === 'outdated') return setting === 'paddle' ? { ask: 'update' } : { ask: null }
  // 설치 안 됨: .env가 paddle이면(쓰려고 한 것) 또는 팀 서버면(실제 인식이 핵심) 매번 물음
  if (setting === 'paddle' || mode === 'server') return { ask: 'install' }
  return skipped ? { ask: null } : { ask: 'install', remember: true }
}

/** 스크립트를 이 창에서 실행 (설치 단계). 성공 여부 */
function runScript(name, env = {}) {
  const result = spawnSync(process.execPath, [path.join(SCRIPTS, name)], {
    cwd: ROOT,
    stdio: 'inherit',
    env: { ...process.env, SETUP_CALLED_BY_LAUNCHER: '1', ...env },
  })
  return !result.error && result.status === 0 ? null : (result.status ?? 1)
}

/** Python을 새로 받아야 하는지 (가상환경이 없고, 컴퓨터에 3.13·3.12도 없고, 받아둔 휴대용도 없음) */
function needsPortablePython() {
  if (existsSync(VENV_PYTHON)) return false
  if (hasPortablePython()) return false
  return process.env.SETUP_PYTHON === 'portable' || !findSystemPython().found
}

/** 기본 준비를 물어본다. 답: true(설치) / false(그대로) — 처음인데 거절하면 여기서 끝냄 */
async function askSetup() {
  const state = setupState()
  if (state === 'ready') return false
  if (state === 'outdated') {
    console.log('\n[업데이트 필요] 코드를 새로 받아서(git pull 등) 패키지 목록이 바뀌었어요 → 패키지를 업데이트해야 해요 (몇 분)')
    const yes = await askYesNo('지금 업데이트할까요?')
    if (!yes) console.log('업데이트 없이 그대로 켜요. 에러가 나면 다시 실행해서 "예"를 고르세요.')
    return yes
  }

  const firstRun = !existsSync(VENV_PYTHON)
  console.log(
    firstRun
      ? '\n[설치 필요] 이 PC에서 처음 실행해서 아래를 설치해야 해요 (인터넷 필요, 몇 분 걸려요)'
      : '\n[설치 필요] 실행에 필요한 패키지가 빠져 있어서 설치해야 해요 (인터넷 필요, 몇 분 걸려요)',
  )
  if (needsPortablePython()) {
    console.log(`  - Python ${PORTABLE_PYTHON_VERSION} — 컴퓨터에 없어서 휴대용으로 받아요 (약 30MB, 이 폴더의 .tools 에만 · 관리자 권한 필요 없음)`)
  }
  console.log('  - 백엔드(파이썬)·화면(npm) 패키지' + (firstRun ? ', 설정 파일(.env)·DB 만들기' : ''))
  const yes = await askYesNo('지금 설치할까요?')
  if (!yes) {
    console.log('\n설치하지 않으면 켤 수 없어요. 준비되면 다시 실행하세요.')
    await waitForEnter('Enter를 누르면 창이 닫혀요 ') // 창이 바로 닫혀서 안내를 못 보는 일이 없게
    process.exit(0)
  }
  return true
}

/** 실제 OCR 설치를 물어본다 (decideOcr). 답: true(설치) */
async function askOcr(mode) {
  const setting = ocrEngineSetting()
  const decision = decideOcr({
    mode,
    state: ocrInstallState(),
    setting,
    skipped: existsSync(OCR_SKIP_FILE),
  })
  if (decision.notice === 'unsupported') {
    console.log(`\n[주의] .env 는 실제 OCR(OCR_ENGINE=paddle)인데, 이 PC(${process.platform}-${process.arch})용 PaddleOCR 설치 파일이 없어요 (Intel Mac·ARM 윈도우 등)`)
    console.log('       → 실제 OCR 없이 켜요 (업로드는 되고 내용은 직접 입력). .env 를 OCR_ENGINE=mock 으로 바꾸면 이 안내가 없어져요')
  }
  if (!decision.ask) return false

  if (decision.ask === 'update') {
    console.log('\n[실제 OCR] OCR 패키지 목록이 바뀌었어요 (git pull 등) → 업데이트해야 해요 (몇 분)')
  } else if (setting === 'paddle') {
    console.log('\n[실제 OCR] .env 에 실제 OCR(OCR_ENGINE=paddle)을 쓰도록 돼 있는데 아직 설치가 안 됐어요')
    console.log(`  ${OCR_SIZE}`)
  } else if (mode === 'server') {
    console.log('\n[실제 OCR] 팀 서버에서 영수증 글자를 실제로 읽으려면 실제 OCR(PaddleOCR)이 필요해요')
    console.log(`  안 하면 가짜 인식(사진과 상관없이 고정 샘플)으로 켜져요. ${OCR_SIZE}`)
  } else {
    console.log('\n[실제 OCR] 영수증 글자를 실제로 읽는 실제 OCR(PaddleOCR)도 설치할 수 있어요')
    console.log('  안 하면 가짜 인식(사진과 상관없이 고정 샘플)으로 켜져요 — 화면만 개발할 거면 필요 없어요')
    console.log(`  ${OCR_SIZE}`)
  }

  const question = decision.ask === 'update' ? '실제 OCR을 업데이트할까요?' : '실제 OCR도 설치할까요?'
  // 입력 창이 아니면 예전과 같게: .env가 paddle일 때만 설치
  const yes = await askYesNo(question, { unattended: setting === 'paddle' })
  if (yes) return true
  if (decision.remember && process.stdin.isTTY) {
    mkdirSync(path.dirname(OCR_SKIP_FILE), { recursive: true })
    writeFileSync(
      OCR_SKIP_FILE,
      '1번 개인 로컬에서 "실제 OCR 설치할까요?"에 아니요라고 답함 → 다시 안 물어봄.\n' +
        '설치하려면 start 파일 메뉴 3번. 이 파일을 지우면 다시 물어봐요.\n',
    )
    console.log('다음부터는 안 물어봐요. 나중에 설치하려면 start 파일을 열고 3번(실제 OCR 설치)을 고르세요.')
  } else {
    console.log('실제 OCR 없이 켜요. 나중에 설치하려면 start 파일을 열고 3번(실제 OCR 설치)을 고르세요.')
  }
  return false
}

/** (Windows) 실제 OCR에 필요한 VC++ 재배포 패키지를 물어본다. 답: true(설치) / false(없어서 실제 OCR도 못 함) / null(이미 있음) */
async function askVcRuntime() {
  if (missingVcRuntimeDlls().length === 0) return null
  console.log("\n[실제 OCR에 필요] 'Microsoft Visual C++ 재배포 가능 패키지(x64)'가 이 PC에 없어요 (Microsoft 공식, 무료)")
  console.log('  설치하려면 관리자 확인 창(사용자 계정 컨트롤)이 한 번 떠요 → "예"를 누르면 돼요')
  const yes = await askYesNo('지금 받아서 설치할까요?', { unattended: false })
  if (!yes) {
    console.log('이게 없으면 실제 OCR이 켜지지 않아서, 실제 OCR 설치도 이번엔 건너뛰어요. 나중에 start 파일 메뉴 3번으로 하세요.')
  }
  return yes
}

/**
 * 설치 순서 (순수 함수 — 테스트 있음): VC++ → 기본 준비 → 실제 OCR
 * VC++는 관리자 확인 창(UAC)에서 사람이 "예"를 눌러야 해서, 몇 분 걸리는 설치 전에 (자리를 비우기 전에)
 */
export function installSteps({ setup, ocr, vcRuntime }) {
  const steps = []
  if (ocr && vcRuntime) steps.push('vc-runtime')
  if (setup) steps.push('setup')
  if (ocr) steps.push('ocr')
  return steps
}

/** VC++ 재배포 패키지 설치. 성공 여부. 실패하면 이유를 찍고 Enter를 기다림 (실제 OCR은 건너뜀) */
async function installVcRuntimeStep(continueText) {
  const result = await installVcRuntime()
  if (!result.ok) {
    console.log(`\n[주의] ${result.message} → 실제 OCR 설치는 건너뛰어요`)
    console.log(`       직접 설치: ${VC_REDIST_URL} → 그다음 start 파일 메뉴 3번`)
    await waitForEnter(`\n${continueText} `)
    return false
  }
  console.log(result.message)
  return true
}

/** 실제 OCR 설치 (setup:ocr). 성공 여부. 실패하면 이유를 찍고 Enter를 기다림 */
async function installOcr(continueText) {
  const failed = runScript('setup-ocr.mjs')
  if (failed !== null) {
    console.log('\n[주의] 실제 OCR 설치에 실패했어요 → 위 메시지(특히 [오류]·Traceback)를 캡처해서 보내주세요.')
    await waitForEnter(`${continueText} `)
    return false
  }
  rmSync(OCR_SKIP_FILE, { force: true })
  return true
}

/**
 * 메뉴 1번·2번: 켜기 전에 빠진 것을 묻고 설치. 끝나면 그대로 이어서 켜면 됨
 * (포트 확인은 부르는 쪽이 먼저 — 켜진 서버가 있으면 설치가 깨짐)
 */
export async function prepareToRun(mode) {
  const setup = await askSetup()
  let ocr = await askOcr(mode)
  const vcRuntime = ocr ? await askVcRuntime() : null
  if (vcRuntime === false) ocr = false

  const continueText = 'Enter를 누르면 실제 OCR 없이 계속 켜요 (그만두려면 창 닫기)'
  let vcReady = true
  for (const step of installSteps({ setup, ocr, vcRuntime })) {
    if (step === 'vc-runtime') {
      vcReady = await installVcRuntimeStep(continueText)
    } else if (step === 'setup') {
      console.log('\n준비(setup)를 시작해요. 몇 분 걸려요.')
      const failed = runScript('setup.mjs')
      if (failed !== null) {
        console.error('\n[실행 실패] 위 메시지(특히 [오류]로 시작하는 줄)를 복사해서 보내주세요.\n')
        process.exit(failed)
      }
    } else if (step === 'ocr' && vcReady) {
      await installOcr(continueText)
    }
  }
}

/** 메뉴 3번: 실제 OCR 설치(이미 있으면 다시 확인). 성공 여부 */
export async function installOcrFromMenu() {
  if (ocrInstallState() === 'unsupported') {
    console.log(`\n이 PC(${process.platform}-${process.arch})용 PaddleOCR 설치 파일이 없어서 실제 OCR을 쓸 수 없어요 (Intel Mac·ARM 윈도우 등).`)
    console.log('이 PC는 가짜 인식으로 개발하고, 실제 인식은 팀 서버 PC에서 확인하세요.')
    await waitForEnter('Enter를 누르면 메뉴로 돌아가요 ')
    return false
  }
  console.log('\n실제 OCR(PaddleOCR)을 설치해요. 필요하면 기본 준비(setup)도 같이 해요.')
  const vcRuntime = await askVcRuntime()
  if (vcRuntime === false) return false
  const continueText = 'Enter를 누르면 메뉴로 돌아가요'
  // 기본 준비는 setup:ocr 안에서 필요하면 함 → 순서는 VC++ → (setup) → 실제 OCR 그대로
  if (vcRuntime && !(await installVcRuntimeStep(continueText))) return false
  return installOcr(continueText)
}
