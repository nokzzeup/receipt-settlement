// Windows: 실제 OCR(PaddleOCR)에 필요한 'Microsoft Visual C++ 재배포 가능 패키지(x64)' 확인·설치
// - 확인: System32에 msvcp140.dll·vcomp140.dll 이 있는지 (backend/app/ocr/winprereq.py 와 같은 두 파일. 최종 확인은 그쪽)
// - 설치: Microsoft 공식 상시 링크에서 받기 → Authenticode 서명이 유효하고 Microsoft Corporation인지 확인 →
//   관리자 확인 창(UAC) → 조용히 설치(/passive, 재부팅 안 함) → DLL 다시 확인
//   UAC 창은 ShellExecute(runas)로만 띄울 수 있어서 PowerShell `Start-Process -Verb RunAs`를 쓴다.
//   명령은 -EncodedCommand(UTF-16LE base64)로 넘김 → .ps1 실행 정책·한글 인코딩과 상관없음
import { spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { askYesNo } from '../ask.mjs'
import { ROOT } from '../lib.mjs'

// Microsoft 공식 상시 링크 (Visual C++ v14, x64). https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist
export const VC_REDIST_URL = 'https://aka.ms/vc14/vc_redist.x64.exe'
const REQUIRED_DLLS = ['msvcp140.dll', 'vcomp140.dll']
const INSTALLER = path.join(ROOT, '.tools', 'vc_redist.x64.exe')

/** 없는 DLL 이름 목록. Windows가 아니면 항상 빈 목록 (인자는 테스트용) */
export function missingVcRuntimeDlls({
  platform = process.platform,
  systemRoot = process.env.SystemRoot ?? 'C:\\Windows',
  exists = existsSync,
} = {}) {
  if (platform !== 'win32') return []
  return REQUIRED_DLLS.filter((dll) => !exists(path.win32.join(systemRoot, 'System32', dll)))
}

/**
 * 받은 설치 파일($env:VC_REDIST_FILE)을 서명 확인 후 관리자 권한으로 설치하는 PowerShell 명령.
 * 종료 코드: 90 = 서명 확인 실패(실행 안 함), 91 = 관리자 확인 창에서 취소, 그 외 = 설치 프로그램의 종료 코드
 */
export function vcRedistInstallScript() {
  return [
    "$ErrorActionPreference = 'Stop'",
    '$file = $env:VC_REDIST_FILE',
    '$sig = Get-AuthenticodeSignature -LiteralPath $file',
    "if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { exit 90 }",
    "try { $p = Start-Process -FilePath $file -ArgumentList '/install','/passive','/norestart' -Verb RunAs -PassThru } catch { exit 91 }",
    '$null = $p.Handle', // 핸들을 먼저 잡아야 끝난 뒤 ExitCode를 읽을 수 있음
    '$p.WaitForExit()',
    'exit $p.ExitCode',
  ].join('\n')
}

/** PowerShell -EncodedCommand 형식 (UTF-16LE → base64) */
export function encodePowerShell(script) {
  return Buffer.from(script, 'utf16le').toString('base64')
}

/** 설치 결과 코드 → { ok, message } */
export function describeVcInstallExit(code) {
  switch (code) {
    case 0:
      return { ok: true, message: 'Visual C++ 재배포 가능 패키지 설치 완료' }
    case 1638:
      return { ok: true, message: 'Visual C++ 재배포 가능 패키지는 이미 더 새 버전이 설치돼 있어요' }
    case 3010:
      return {
        ok: true,
        message: 'Visual C++ 재배포 가능 패키지 설치 완료 — 실제 OCR이 안 켜지면 PC를 재시작한 뒤 다시 실행하세요',
      }
    case 90:
      return { ok: false, message: '받은 설치 파일의 Microsoft 서명을 확인하지 못해서 실행하지 않았어요' }
    case 91:
    case 1223:
    case 1602:
      return { ok: false, message: '관리자 확인 창이나 설치 창에서 취소했어요' }
    default:
      return { ok: false, message: `Visual C++ 설치 프로그램이 오류 코드 ${code}로 끝났어요` }
  }
}

/** 받아서 설치. 결과 { ok, message } (실패해도 예외 없이) */
export async function installVcRuntime() {
  console.log('\nMicrosoft Visual C++ 재배포 가능 패키지를 받는 중... (Microsoft 공식 파일)')
  let data
  try {
    const response = await fetch(VC_REDIST_URL, { signal: AbortSignal.timeout(600_000) })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    data = Buffer.from(await response.arrayBuffer())
  } catch (error) {
    return { ok: false, message: `설치 파일을 받지 못했어요 (${error.message}) — 인터넷 연결을 확인하세요` }
  }
  mkdirSync(path.dirname(INSTALLER), { recursive: true })
  writeFileSync(INSTALLER, data)

  console.log('관리자 확인 창(사용자 계정 컨트롤)이 뜨면 "예"를 누르세요. 설치 진행 창이 잠깐 떴다가 닫혀요.')
  const systemPowerShell = path.join(process.env.SystemRoot ?? 'C:\\Windows', 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
  const result = spawnSync(
    existsSync(systemPowerShell) ? systemPowerShell : 'powershell.exe',
    ['-NoProfile', '-NonInteractive', '-EncodedCommand', encodePowerShell(vcRedistInstallScript())],
    { stdio: 'inherit', env: { ...process.env, VC_REDIST_FILE: INSTALLER } },
  )
  try {
    rmSync(INSTALLER, { force: true })
  } catch {
    // 설치 프로그램이 아직 잡고 있으면 다음에 덮어씀
  }
  if (result.error) return { ok: false, message: `PowerShell을 실행하지 못했어요 (${result.error.message})` }

  const outcome = describeVcInstallExit(result.status)
  if (!outcome.ok) return outcome
  const missing = missingVcRuntimeDlls()
  if (missing.length) {
    return { ok: false, message: `설치 후에도 ${missing.join(', ')} 파일이 없어요 — PC를 재시작한 뒤 다시 실행하세요` }
  }
  return outcome
}

/**
 * 없으면 그 자리에서 묻고 설치 (npm run setup:ocr 단독 실행용). true = 준비됨
 * alreadyChecked: 다른 확인(winprereq.py)에서 이미 없다고 나옴 → 여기 확인과 상관없이 물어봄
 */
export async function offerVcRuntime({ alreadyChecked = false } = {}) {
  if (!alreadyChecked && missingVcRuntimeDlls().length === 0) return true
  console.log("\n[필요] 실제 OCR에는 'Microsoft Visual C++ 재배포 가능 패키지(x64)'가 있어야 해요 (Microsoft 공식, 무료).")
  const yes = await askYesNo('Microsoft 공식 설치 파일을 받아서 지금 설치할까요? (관리자 확인 창이 한 번 떠요)', {
    unattended: false, // 관리자 확인 창은 사람이 눌러야 함
  })
  if (!yes) return false
  const result = await installVcRuntime()
  console.log(result.ok ? result.message : `[오류] ${result.message}\n       직접 설치: ${VC_REDIST_URL}`)
  return result.ok
}
