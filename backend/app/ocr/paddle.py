"""PaddleOcrEngine — 실제 OCR (3단계, 담당: 김도현).

이 버전 기준으로 작성·확인함: paddlepaddle 3.3.1, paddleocr 3.7.0, paddlex 3.7.2 → backend/requirements-ocr.txt
버전을 올리면 아래 옵션 이름·결과 모양이 바뀔 수 있다 → 다시 확인하고 npm run ocr:eval 로 전후 비교할 것

설정 근거 (2026-10-08, 시험 영수증 사진, 2코어 CPU에서 직접 측정 — 실제 영수증 데이터로 다시 잴 것)
- 모델: PP-OCRv5_mobile_det(글자 위치 찾기) + korean_PP-OCRv5_mobile_rec(한국어 읽기)
  lang="korean" 기본값의 검출 모델(server_det)은 한 장 약 11초 vs mobile_det 약 3초, 찾은 글자 박스 수는 거의 같음
- enable_mkldnn=False: paddlepaddle 3.3.1의 CPU 가속(oneDNN) 경로에서 NotImplementedError
  (ConvertPirAttribute2RuntimeAttribute)로 인식이 실패함 → 끄면 정상
- 문서 방향 분류 끔 (2026-11-28 변경): 시험 사진에선 거꾸로 찍은 것도 바로잡았지만, 실제 영수증 54장에선
  오히려 사진을 잘못 돌려 글자가 깨지는 경우가 많았음 → 끄니 합계 정답 68% → 77% (같은 파서 기준)
- 작은 사진은 전처리에서 긴 변 1600px까지 확대 (preprocess.upscale_small)
- 휜 종이 펴기(UVDoc)·글줄 방향 분류는 끔: 느리고, 영수증은 가로 글줄이라 필요 없음
- 검출 입력은 긴 변 1600px까지: 폰 원본(3000px+)을 그대로 넣으면 몇 배 느려짐
- 모델 파일(약 25MB)은 처음 쓸 때 자동으로 받아서 레포 맨 위 .tools/paddlex 에 저장 (git 제외)
  단 Windows에서 이 경로에 한글이 있으면 %LOCALAPPDATA%\\receipt-settlement\\paddlex 에 저장 → model_cache_dir

결과 좌표는 방향 보정이 끝난 이미지 기준이다 (OcrRawResult 계약: 4점, 좌상 → 우상 → 우하 → 좌하)
"""

import logging
import os
import time
from collections.abc import Mapping
from pathlib import PurePath

from app.core.config import REPO_ROOT
from app.ocr.base import OcrEngine
from app.ocr.convert import to_raw_result
from app.ocr.schemas import OcrRawResult

logger = logging.getLogger(__name__)

DETECTION_MODEL = "PP-OCRv5_mobile_det"
RECOGNITION_MODEL = "korean_PP-OCRv5_mobile_rec"
DETECTION_MAX_SIDE = 1600

# 엔진·전처리 설정이 바뀌면 이 값을 바꾼다 → 정확도 측정(npm run ocr:eval)이 저장해 둔 OCR 결과를 버리고 다시 인식
ENGINE_SIGNATURE = f"paddleocr-3.7.0/{DETECTION_MODEL}/{RECOGNITION_MODEL}/det{DETECTION_MAX_SIDE}/upright/up1600/v2"


def model_cache_dir(
    repo_root: PurePath = REPO_ROOT, os_name: str = os.name, env: Mapping[str, str] = os.environ
) -> PurePath:
    """모델 파일을 받아 둘 폴더. 기본은 레포 맨 위 .tools/paddlex.

    Windows에서 이 경로에 한글 같은 영문이 아닌 글자가 있으면 Paddle의 C++ 모델 로더가 파일을 빈 내용으로 읽어서
    '[json.exception.parse_error.101] ... attempting to parse an empty input'으로 실패한다 (2026-11-24, OneDrive\\바탕 화면)
    → 그럴 땐 영문으로만 된 사용자 폴더(LOCALAPPDATA), 사용자 이름이 한글이면 C:\\ProgramData 아래에 받는다.
    """
    default = repo_root / ".tools" / "paddlex"
    if os_name != "nt" or str(default).isascii():
        return default
    for name in ("LOCALAPPDATA", "PROGRAMDATA"):
        base = env.get(name, "")
        if base and base.isascii():
            return type(repo_root)(base) / "receipt-settlement" / "paddlex"
    raise RuntimeError(
        f"프로젝트 경로에 한글 등 영문이 아닌 글자가 있어서 실제 OCR 모델 파일을 열 수 없어요 ({repo_root}) "
        "→ 창을 모두 닫고 폴더를 통째로 C:\\dev 같은 영문 경로로 옮긴 뒤 다시 실행하세요"
    )


class PaddleOcrEngine(OcrEngine):
    name = "paddle"

    def __init__(self) -> None:
        # paddlex는 import될 때 이 값을 읽는다 → import 전에 설정 (모델 저장 위치)
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(model_cache_dir()))
        try:
            from paddleocr import PaddleOCR
        except ImportError as error:
            # 설치는 됐는데 Windows에 C++ 런타임이 없어서 DLL을 못 불러온 경우가 흔함 → 그 안내를 먼저
            from app.ocr.winprereq import install_hint, missing_runtime_dlls

            missing = missing_runtime_dlls()
            if missing:
                raise RuntimeError(install_hint(missing)) from error
            raise RuntimeError(f"PaddleOCR를 불러오지 못했습니다 ({error}) → npm run setup:ocr 를 실행하세요") from error

        started = time.perf_counter()
        self._ocr = PaddleOCR(
            text_detection_model_name=DETECTION_MODEL,
            text_recognition_model_name=RECOGNITION_MODEL,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            text_det_limit_type="max",
            text_det_limit_side_len=DETECTION_MAX_SIDE,
            enable_mkldnn=False,
        )
        logger.info("PaddleOCR 준비 완료 (%.1f초)", time.perf_counter() - started)

    def recognize(self, image_bytes: bytes) -> OcrRawResult:
        from app.ocr.preprocess import preprocess  # OpenCV는 OCR 패키지가 있을 때만 있음

        image = preprocess(image_bytes)
        result = self._ocr.predict(image)[0]
        return to_raw_result(self.name, result["rec_texts"], result["rec_scores"], result["rec_polys"])
