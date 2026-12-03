"""실제 OCR 모델 저장 위치.

Windows에서 모델 경로에 한글 같은 영문이 아닌 글자가 있으면 Paddle의 C++ 모델 로더가 파일을 빈 내용으로 읽어서
`[json.exception.parse_error.101] ... attempting to parse an empty input`으로 실패한다
(2026-11-24, C:\\Users\\trans\\OneDrive\\바탕 화면\\receipt-settlement-main 에서 실제로 발생).
"""

from pathlib import PurePosixPath, PureWindowsPath

import pytest

from app.ocr.paddle import model_cache_dir

WINDOWS_ENV = {"LOCALAPPDATA": r"C:\Users\trans\AppData\Local", "PROGRAMDATA": r"C:\ProgramData"}


def test_default_is_tools_folder_in_repo() -> None:
    root = PurePosixPath("/home/me/receipt-settlement")
    assert model_cache_dir(root, os_name="posix", env={}) == root / ".tools" / "paddlex"


def test_windows_english_path_keeps_tools_folder_in_repo() -> None:
    root = PureWindowsPath(r"C:\dev\receipt-settlement")
    assert model_cache_dir(root, os_name="nt", env=WINDOWS_ENV) == root / ".tools" / "paddlex"


def test_windows_korean_path_moves_models_to_local_app_data() -> None:
    root = PureWindowsPath(r"C:\Users\trans\OneDrive\바탕 화면\receipt-settlement-main")
    expected = PureWindowsPath(r"C:\Users\trans\AppData\Local\receipt-settlement\paddlex")
    assert model_cache_dir(root, os_name="nt", env=WINDOWS_ENV) == expected


def test_windows_korean_user_name_falls_back_to_program_data() -> None:
    root = PureWindowsPath(r"C:\Users\홍길동\Desktop\receipt-settlement")
    env = {"LOCALAPPDATA": r"C:\Users\홍길동\AppData\Local", "PROGRAMDATA": r"C:\ProgramData"}
    expected = PureWindowsPath(r"C:\ProgramData\receipt-settlement\paddlex")
    assert model_cache_dir(root, os_name="nt", env=env) == expected


def test_windows_without_any_english_folder_says_to_move_project() -> None:
    root = PureWindowsPath(r"C:\Users\홍길동\Desktop\receipt-settlement")
    with pytest.raises(RuntimeError, match="영문 경로"):
        model_cache_dir(root, os_name="nt", env={"LOCALAPPDATA": r"C:\Users\홍길동\AppData\Local"})


def test_mac_korean_path_is_fine() -> None:
    # macOS·Linux는 경로가 UTF-8이라 C++에서도 그대로 열림
    root = PurePosixPath("/Users/me/바탕 화면/receipt-settlement")
    assert model_cache_dir(root, os_name="posix", env={}) == root / ".tools" / "paddlex"
