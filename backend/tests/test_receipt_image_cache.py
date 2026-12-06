"""영수증 원본 이미지가 다른 영수증 사진으로 바뀌어 보이던 문제 (2026-12-03 팀 재시험)

SQLite는 마지막 줄을 지우면 그 번호를 다시 쓴다 → 지출을 지우고 새로 올리면 같은 /expenses/{id}/image 주소가 됨.
이미지 응답을 브라우저가 하루 동안 그대로 쓰게(max-age) 해 두어서 새 영수증에 지운 영수증 사진이 보였다.
"""

from fastapi.testclient import TestClient

from tests.conftest import FAKE_JPEG, upload_receipt, url


def test_new_upload_after_delete_shows_its_own_image(client: TestClient, team: dict) -> None:
    first = upload_receipt(client, team["alice"], team["org_id"], data=FAKE_JPEG + b"first").json()
    assert client.delete(url(team, first["id"]), headers=team["alice"]).status_code == 204
    second = upload_receipt(client, team["alice"], team["org_id"], data=FAKE_JPEG + b"second").json()
    assert second["id"] == first["id"]  # 번호 재사용 (그래서 주소가 같음)

    response = client.get(url(team, second["id"], "/image"), headers=team["alice"])
    assert response.content == FAKE_JPEG + b"second"
    # 브라우저가 저장해 둔 사진을 쓰기 전에 매번 서버에 확인하게 (주소가 같아도 새 사진을 받음)
    assert "no-cache" in response.headers["cache-control"]
    assert "max-age=86400" not in response.headers["cache-control"]
