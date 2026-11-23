// 실행 창의 "인식(OCR):" 한 줄 (lib.mjs checkOcrStatus)
import assert from 'node:assert/strict'
import http from 'node:http'
import { after, before, test } from 'node:test'

import { checkOcrStatus } from '../lib.mjs'

let server
let baseUrl
before(async () => {
  server = http.createServer((_, response) => {
    response.setHeader('content-type', 'application/json')
    response.end(JSON.stringify({ status: 'ok', database: 'ok', ocr: 'pending' }))
  })
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
  baseUrl = `http://127.0.0.1:${server.address().port}`
})
after(() => server.close())

test('첫 업로드 때 불러올 예정(pending)이고 설치돼 있으면 그대로', async () => {
  const status = await checkOcrStatus(baseUrl, { installState: 'installed' })
  assert.equal(status.ocr, 'pending')
  assert.match(status.text, /첫 업로드/)
})

test('.env는 실제 OCR인데 설치가 안 돼 있으면(설치 실패·거절) "첫 업로드 때" 대신 직접 입력이라고 알린다', async () => {
  for (const installState of ['missing', 'unsupported']) {
    const status = await checkOcrStatus(baseUrl, { installState })
    assert.equal(status.ocr, 'unavailable', installState)
    assert.match(status.text, /직접 입력/)
    assert.doesNotMatch(status.text, /첫 업로드 때 모델/)
  }
})
