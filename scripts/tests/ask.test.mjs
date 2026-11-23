// npm run test:scripts — 실행 스크립트(scripts/)의 순수 로직 테스트 (node:test, 설치할 것 없음)
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import path from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'

import { parseYesNo } from '../ask.mjs'

const ASK_MODULE = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'ask.mjs')

test('빈 입력은 null (기본값은 묻는 쪽이 정함)', () => {
  assert.equal(parseYesNo(''), null)
  assert.equal(parseYesNo('   '), null)
})

test('예로 받는 입력: y·yes·한/영 키가 한글일 때 ㅛ·ㅇ·ㅇㅇ·예·네·응, 전각 Ｙ', () => {
  for (const text of ['y', 'Y', ' yes ', 'YES', 'ㅛ', 'ㅇ', 'ㅇㅇ', '예', '네', '응', 'Ｙ']) {
    assert.equal(parseYesNo(text), true, text)
  }
})

test('아니요로 받는 입력: n·no·ㅜ·ㄴ·ㄴㄴ·아니·아니요', () => {
  for (const text of ['n', 'N', ' no', 'ㅜ', 'ㄴ', 'ㄴㄴ', '아니', '아니요', 'Ｎ']) {
    assert.equal(parseYesNo(text), false, text)
  }
})

test('모르는 입력은 null (다시 묻기)', () => {
  for (const text of ['x', '2', 'yep', '몰라']) {
    assert.equal(parseYesNo(text), null, text)
  }
})

test('입력 창이 없으면(파이프·자동 실행) 묻지 않고 unattended 값으로 답한다', () => {
  const script = `
    const { askYesNo } = await import(${JSON.stringify(new URL(`file://${ASK_MODULE}`).href)})
    const answer = await askYesNo('설치할까요?', { defaultYes: true, unattended: false })
    console.log('ANSWER=' + answer)
  `
  const result = spawnSync(process.execPath, ['--input-type=module', '-e', script], {
    input: 'y\n', // 파이프로 넣어도 읽지 않아야 함
    encoding: 'utf8',
    timeout: 10_000,
  })
  assert.equal(result.status, 0, result.stderr)
  assert.match(result.stdout, /ANSWER=false/)
  assert.match(result.stdout, /설치할까요\?/) // 무엇을 자동으로 골랐는지 창에 남긴다
})
