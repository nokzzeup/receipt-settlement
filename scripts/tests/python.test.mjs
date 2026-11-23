// 가상환경을 만들 Python 고르기 (bootstrap/python.mjs)
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { test } from 'node:test'

import { PORTABLE_PYTHON_VERSION, findSystemPython, hasPortablePython } from '../bootstrap/python.mjs'

test('컴퓨터 Python 중 처음 나오는 3.13·3.12를 고르고, 못 쓰는 버전은 따로 모은다', () => {
  const versions = { py: null, python: '3.14', python3: '3.13', python3x: '3.12' }
  const candidates = [['py', ['-3.13']], ['python', []], ['python3', []], ['python3x', []]]
  const result = findSystemPython({ candidates, versionOf: (command) => versions[command] })
  assert.deepEqual(result.found, { command: 'python3', args: [], version: '3.13' })
  assert.deepEqual(result.unsupported, ['3.14'])
})

test('쓸 수 있는 Python이 없으면 found는 null', () => {
  const result = findSystemPython({ candidates: [['python', []]], versionOf: () => '3.11' })
  assert.equal(result.found, null)
  assert.deepEqual(result.unsupported, ['3.11'])
})

test('휴대용 Python을 이미 받아뒀는지 (.tools/python/cpython-<버전>-*)', () => {
  const dir = mkdtempSync(path.join(os.tmpdir(), 'portable-python-'))
  try {
    assert.equal(hasPortablePython(path.join(dir, 'none')), false)
    mkdirSync(path.join(dir, 'cpython-3.12.9-windows-x86_64-none'))
    assert.equal(hasPortablePython(dir), false)
    mkdirSync(path.join(dir, `cpython-${PORTABLE_PYTHON_VERSION}-windows-x86_64-none`))
    assert.equal(hasPortablePython(dir), true)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})
