// Windows: 실제 OCR에 필요한 Visual C++ 재배포 가능 패키지 확인·설치 (bootstrap/vcredist.mjs)
import assert from 'node:assert/strict'
import path from 'node:path'
import { test } from 'node:test'

import {
  describeVcInstallExit,
  encodePowerShell,
  missingVcRuntimeDlls,
  vcRedistInstallScript,
} from '../bootstrap/vcredist.mjs'

test('Windows가 아니면 확인할 것 없음', () => {
  assert.deepEqual(missingVcRuntimeDlls({ platform: 'darwin', exists: () => false }), [])
})

test('System32에 두 DLL이 다 있으면 빈 목록', () => {
  const seen = []
  const result = missingVcRuntimeDlls({
    platform: 'win32',
    systemRoot: 'C:\\Windows',
    exists: (file) => seen.push(file) > 0,
  })
  assert.deepEqual(result, [])
  assert.deepEqual(seen, [
    path.win32.join('C:\\Windows', 'System32', 'msvcp140.dll'),
    path.win32.join('C:\\Windows', 'System32', 'vcomp140.dll'),
  ])
})

test('없는 DLL만 돌려준다 (backend/app/ocr/winprereq.py 와 같은 두 파일)', () => {
  const result = missingVcRuntimeDlls({
    platform: 'win32',
    systemRoot: 'C:\\Windows',
    exists: (file) => !file.endsWith('vcomp140.dll'),
  })
  assert.deepEqual(result, ['vcomp140.dll'])
})

test('설치 결과 코드 해석', () => {
  assert.equal(describeVcInstallExit(0).ok, true)
  assert.equal(describeVcInstallExit(1638).ok, true) // 더 새 버전이 이미 있음
  const reboot = describeVcInstallExit(3010)
  assert.equal(reboot.ok, true)
  assert.match(reboot.message, /재시작/)
  assert.match(describeVcInstallExit(90).message, /서명/)
  assert.match(describeVcInstallExit(91).message, /취소/) // 관리자 확인 창에서 아니요
  assert.match(describeVcInstallExit(1602).message, /취소/)
  assert.equal(describeVcInstallExit(1603).ok, false)
  assert.match(describeVcInstallExit(1603).message, /1603/)
})

test('설치 파일을 실행하기 전에 Microsoft 서명부터 확인하고, 관리자 권한으로 조용히 설치한다', () => {
  const script = vcRedistInstallScript()
  const signatureAt = script.indexOf('Get-AuthenticodeSignature')
  assert.ok(signatureAt >= 0)
  assert.ok(signatureAt < script.indexOf('Start-Process'))
  assert.match(script, /O=Microsoft Corporation/)
  assert.match(script, /-Verb RunAs/)
  assert.match(script, /'\/install','\/passive','\/norestart'/)
  assert.doesNotMatch(script, /"/) // 따옴표 문제 없게 작은따옴표만
})

test('PowerShell 명령은 UTF-16LE base64로 넘긴다 (-EncodedCommand)', () => {
  const encoded = encodePowerShell("Write-Host 'ok'")
  assert.equal(Buffer.from(encoded, 'base64').toString('utf16le'), "Write-Host 'ok'")
})
