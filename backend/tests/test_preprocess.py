"""OCR 전처리 — 작은 사진 확대 (OCR 패키지가 있는 PC에서만 실행)"""

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from app.ocr.preprocess import upscale_small  # noqa: E402


def test_small_web_image_is_enlarged_to_1600() -> None:  # 시험 영수증 대부분이 316×632 같은 웹 이미지
    image = np.zeros((632, 316, 3), np.uint8)
    assert upscale_small(image).shape[:2] == (1600, 800)


def test_enlarge_at_most_three_times() -> None:
    assert upscale_small(np.zeros((360, 360, 3), np.uint8)).shape[:2] == (1080, 1080)


def test_phone_photo_is_left_as_is() -> None:  # 폰 원본(3000px+)은 limit_size가 3200으로 줄인 뒤 그대로
    image = np.zeros((3200, 2400, 3), np.uint8)
    assert upscale_small(image) is image
    near = np.zeros((1550, 1000, 3), np.uint8)  # 5% 이내 차이는 확대 안 함
    assert upscale_small(near) is near
