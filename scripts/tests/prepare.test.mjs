// 실행 전 준비(prepare.mjs): 실제 OCR 설치를 물어볼지 정하는 표
import assert from 'node:assert/strict'
import { test } from 'node:test'

import { ocrInstallState } from '../lib.mjs'
import { decideOcr } from '../prepare.mjs'

const cases = [
  // [설명, 입력, 기대]
  ['설치돼 있으면 안 물음', { mode: 'server', state: 'installed', setting: 'paddle', skipped: false }, { ask: null }],
  ['설치돼 있는데 mock으로 꺼둔 건 일부러 끈 것', { mode: 'dev', state: 'installed', setting: 'mock', skipped: false }, { ask: null }],
  ['패키지 목록이 바뀌었고 paddle이면 업데이트 질문', { mode: 'dev', state: 'outdated', setting: 'paddle', skipped: false }, { ask: 'update' }],
  ['패키지 목록이 바뀌었어도 mock이면 안 물음', { mode: 'server', state: 'outdated', setting: 'mock', skipped: false }, { ask: null }],
  ['.env가 paddle인데 설치 안 됨 → 개인 로컬도 물음', { mode: 'dev', state: 'missing', setting: 'paddle', skipped: true }, { ask: 'install' }],
  ['.env가 paddle인데 설치 안 됨 → 팀 서버도 물음', { mode: 'server', state: 'missing', setting: 'paddle', skipped: false }, { ask: 'install' }],
  ['팀 서버는 없으면 매번 물음 (거절 기억 무시)', { mode: 'server', state: 'missing', setting: 'mock', skipped: true }, { ask: 'install' }],
  ['개인 로컬은 처음 한 번 묻고 거절하면 기억', { mode: 'dev', state: 'missing', setting: 'mock', skipped: false }, { ask: 'install', remember: true }],
  ['개인 로컬에서 거절한 적 있으면 안 물음', { mode: 'dev', state: 'missing', setting: 'mock', skipped: true }, { ask: null }],
  ['지원 안 되는 PC인데 paddle이면 안내만', { mode: 'server', state: 'unsupported', setting: 'paddle', skipped: false }, { ask: null, notice: 'unsupported' }],
  ['지원 안 되는 PC + mock이면 아무것도 안 함', { mode: 'server', state: 'unsupported', setting: 'mock', skipped: false }, { ask: null }],
]

for (const [name, input, expected] of cases) {
  test(`decideOcr: ${name}`, () => {
    assert.deepEqual(decideOcr(input), expected)
  })
}

test('실제 OCR 설치 파일이 없는 조합(Intel Mac·ARM 윈도우)은 unsupported', () => {
  assert.equal(ocrInstallState('darwin-x64'), 'unsupported')
  assert.equal(ocrInstallState('win32-arm64'), 'unsupported')
})

test('설치 순서: VC++(관리자 확인 창 — 사람이 있을 때) → 기본 준비 → 실제 OCR', async () => {
  const { installSteps } = await import('../prepare.mjs')
  assert.deepEqual(installSteps({ setup: true, ocr: true, vcRuntime: true }), ['vc-runtime', 'setup', 'ocr'])
  assert.deepEqual(installSteps({ setup: true, ocr: false, vcRuntime: null }), ['setup'])
  assert.deepEqual(installSteps({ setup: false, ocr: true, vcRuntime: null }), ['ocr'])
  assert.deepEqual(installSteps({ setup: false, ocr: false, vcRuntime: null }), [])
})
