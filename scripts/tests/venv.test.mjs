// 폴더를 통째로 옮긴 경우: 휴대용 Python(.tools/python)으로 만든 가상환경은 pyvenv.cfg의 home이 옛 위치를 가리켜서 깨짐
// (Windows의 .venv\Scripts\python.exe는 home의 python.exe를 실행하는 작은 실행 파일이라 파일은 있는데 실행이 안 됨)
import assert from 'node:assert/strict'
import { mkdtempSync, writeFileSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { test } from 'node:test'

import { venvBaseExists } from '../lib.mjs'

function venvWithHome(home) {
  const dir = mkdtempSync(path.join(os.tmpdir(), 'venv-'))
  writeFileSync(path.join(dir, 'pyvenv.cfg'), `home = ${home}\ninclude-system-site-packages = false\nversion = 3.13.15\n`)
  return dir
}

test('가상환경을 만든 Python이 그대로 있으면 정상', () => {
  const python = mkdtempSync(path.join(os.tmpdir(), 'python-'))
  assert.equal(venvBaseExists(venvWithHome(python)), true)
})

test('폴더를 옮겨서 가상환경을 만든 Python이 없어졌으면 다시 만들어야 함', () => {
  const moved = path.join(os.tmpdir(), 'moved-away', '.tools', 'python', 'cpython-3.13.15')
  assert.equal(venvBaseExists(venvWithHome(moved)), false)
})

test('pyvenv.cfg가 없으면 여기서 판단하지 않음 (setup이 다시 만듦)', () => {
  assert.equal(venvBaseExists(mkdtempSync(path.join(os.tmpdir(), 'venv-'))), true)
})
