"""실제 영수증 54장 시험(2026-11-28)에서 나온 실패 유형을 줄여서 재현한 테스트.

영수증 사진·원문은 레포에 넣지 않는다(카드번호·개인정보). 실제 OCR 출력에서 문제가 된 줄 모양만 옮겨 적었다.
괄호 안 번호는 시험 영수증 번호.
"""

from datetime import datetime

from app.core.timezone import KST
from app.ocr import OcrLine, OcrRawResult
from app.parsing import ReceiptItem, parse

H = 20  # 글자 높이
COLUMNS = (20, 300, 400, 500)  # 한 행에 여러 칸을 줄 때 기본 x 위치 (이름 · 단가 · 수량 · 금액)


def receipt(*rows: str | tuple[str, ...]) -> OcrRawResult:
    """행 목록 → OCR 결과. 문자열 하나 = 한 박스, 튜플 = 칸마다 박스 (COLUMNS 위치, 칸이 적으면 오른쪽 정렬)"""
    lines: list[OcrLine] = []
    for index, row in enumerate(rows):
        y = 20 + index * 40
        cells = (row,) if isinstance(row, str) else row
        xs = COLUMNS[: len(cells)] if len(cells) == 1 else (COLUMNS[0], *COLUMNS[len(COLUMNS) - len(cells) + 1 :])
        for text, x in zip(cells, xs, strict=True):
            width = 12 * len(text) + 4
            lines.append(OcrLine(text=text, confidence=0.9, bbox=((x, y), (x + width, y), (x + width, y + H), (x, y + H))))
    return OcrRawResult(engine="test", lines=lines)


def item(name: str, amount: int, quantity: int = 1, unit_price: int | None = None) -> ReceiptItem:
    return ReceiptItem(name=name, quantity=quantity, unit_price=unit_price, amount=amount)


# ---------- 합계 ----------


def test_total_with_won_sign_read_as_w() -> None:  # (19) 합 계 W21,000
    assert parse(receipt("샌드위치 15,500", ("합", "계", "W21,000"))).total_amount == 21000


def test_total_with_period_as_thousands_separator() -> None:  # (21) W360.000
    assert parse(receipt(("합", "계", "W360.000"))).total_amount == 360000


def test_total_split_after_comma_is_joined() -> None:  # (39) 받을금액 10, 100
    assert parse(receipt(("받을금액", "10,", "100"))).total_amount == 10100


def test_total_label_missing_first_letter() -> None:  # (31·35) '합'을 못 읽고 '계'만
    fields = parse(receipt(("깐마늘(300g/봉)", "2,480", "2", "4,960"), ("부가세", "450"), ("계", "4,960")))
    assert fields.total_amount == 4960


def test_received_cash_and_change_are_not_total() -> None:  # (26)
    fields = parse(receipt(("새콤달콤풍선껌", "500"), ("계", "w500"), ("받은 돈", "*1,000"), ("잔 돈", "#500"), ("현 금", "#1,000")))
    assert fields.total_amount == 500


def test_card_discount_after_total_gives_paid_amount() -> None:  # (35) 합계 뒤 카드할인 → 결제대상금액
    fields = parse(receipt(("양념등심돈까스", "16,980", "1", "16,980"), ("합 계", "16,980"), (":2211101938", "-5,000"), "11,980"))
    assert fields.total_amount == 11980
    assert sum(i.amount for i in fields.items) == 11980


def test_repeated_amount_is_total_when_label_unreadable() -> None:  # (13) '받을금액' 글자를 못 읽음
    fields = parse(receipt(("레드벨벳토르타", "4,500", "1", "4,500"), ("금 O", "4,500"), "4,500"))
    assert fields.total_amount == 4500


def test_unicode_minus_sign() -> None:  # (16) −300
    fields = parse(receipt(("아메리카노", "1,800", "2", "3,600"), ("컵보증금환", "1", "−300", "−300"), ("합계금액:", "3,300")))
    assert item("컵보증금환", -300) in fields.items


# ---------- 품목 구간 ----------


def test_tax_rows_are_not_items() -> None:  # (38)
    fields = parse(
        receipt(
            ("상품명", "단 가 수량", "금 액"),
            ("삼화만능된장1kg", "4,300", "1", "4,300"),
            ("과 세 물 품", "3,909"),
            ("부 가 세", "391"),
            ("합 계", "4,300"),
            ("결제대상금액", "4,300"),
        )
    )
    assert fields.items == [item("삼화만능된장1kg", 4300, 1, 4300)]
    assert fields.total_amount == 4300


def test_misread_total_row_equal_to_total_is_not_item() -> None:  # (53) 총구매액 → '종구 배에 A'
    fields = parse(
        receipt(
            ("생자몽하이볼캔500ml", "4", "18,000"),
            ("* 상품 할인", "-2,000"),
            ("종구 배에 A", "4", "16,000"),
            ("*결제 금액", "16,000"),
        )
    )
    assert fields.items == [item("생자몽하이볼캔500ml", 18000, 4, 4500), item("상품 할인", -2000)]


def test_gift_certificate_after_total_is_not_item() -> None:  # (22) 상품권으로 낸 돈
    fields = parse(
        receipt(
            ("더고기 일반미", "1", "6,000"),
            ("합", "계", "6,000"),
            ("거 스 름", "4,000"),
            ("현", "금", "4,000"),
            ("롯데상품권", "10,000원권", "1", "10,000"),
        )
    )
    assert fields.items == [item("더고기 일반미", 6000, 1, 6000)]
    assert fields.total_amount == 6000


def test_discounts_after_quantity_subtotal_are_items() -> None:  # (54) GS25: 합계수량/금액 뒤 할인 줄
    fields = parse(
        receipt(
            ("크림소보로빵", "1", "1,500"),
            ("허니유자280ML", "2", "3,200"),
            ("합계수량/금액", "3", "4,700"),
            ("해피포인트할인", "-700"),
            ("판촉/할인", "-320"),
            ("과세 매출", "3,345"),
            ("부가세", "335"),
            ("합", "계", "3,680"),
        )
    )
    assert [i.amount for i in fields.items] == [1500, 3200, -700, -320]
    assert fields.total_amount == 3680


def test_summary_row_with_item_words_is_not_header() -> None:  # (31) '총 품목 수량 12'를 머리글로 봄
    fields = parse(receipt(("에니파워부탄가스", "4,290", "1", "4,290"), ("총 품목 수량", "1"), ("합", "계", "4,290")))
    assert fields.items == [item("에니파워부탄가스", 4290, 1, 4290)]


def test_header_with_split_words_still_reads_amounts() -> None:  # (03·17·35) '금 액'이 두 박스
    fields = parse(receipt(("상품명", "단 가", "수량", "금 액"), ("노브랜드 굿밀크우", "1,680", "1", "1,680"), ("합 계", "1,680")))
    assert fields.items == [item("노브랜드 굿밀크우", 1680, 1, 1680)]


def test_items_stop_when_sum_reaches_total() -> None:  # (12·15) 못 읽은 과세·부가세 줄이 품목으로
    fields = parse(
        receipt(
            ("정통바게트", "2,400", "1", "2,400"),
            ("애호박", "1,380", "1", "1,380"),
            ("품품세계", "3,436"),
            ("과부할액 가", "344"),
            ("결제대상금액", "3,780"),
        )
    )
    assert [i.name for i in fields.items] == ["정통바게트", "애호박"]


def test_zero_amount_lines_are_not_items() -> None:  # (36) 아이스크림 맛 선택 줄
    fields = parse(receipt(("파인트", "1", "8,200"), (">바람과함께사라지다", "1", "0"), ("합계", "8,200")))
    assert fields.items == [item("파인트", 8200, 1, 8200)]


# ---------- 품목 한 줄 ----------


def test_name_on_row_above_masked_barcode() -> None:  # (31·35) 이름 줄 + 바코드(마스킹) 줄
    fields = parse(receipt("어메이징 닭강정", ("*********9803", "13,980", "1", "13,980"), ("합계", "13,980")))
    assert fields.items == [item("어메이징 닭강정", 13980, 1, 13980)]


def test_barcode_only_item_keeps_code_as_name() -> None:  # (05) 이름 없이 바코드만 찍힌 품목
    fields = parse(receipt(("아이스크림", "250", "3", "750"), ("*********8654", "1,380", "2", "2,760"), ("합계", "3,510")))
    assert fields.items[1] == item("*********8654", 2760, 2, 1380)


def test_noise_letter_in_quantity_column() -> None:  # (05·09) 수량 1·2를 C·•로 읽음
    fields = parse(receipt(("닭한마리쌀국수", "9,000", "•", "9,000"), ("후레시참치", "1,380", "C", "2,760"), ("합계", "11,760")))
    assert fields.items == [item("닭한마리쌀국수", 9000, 1, 9000), item("후레시참치", 2760, 2, 1380)]


def test_quantity_with_unit_and_discount_column() -> None:  # (45) '000001 A01 숙성삼겹살' / '19,000 16개 0 304,000'
    fields = parse(receipt("000001 A01 숙성삼겹살", ("19,000", "16개", "0", "304,000"), ("합", "계", "304,000")))
    assert fields.items == [item("숙성삼겹살", 304000, 16, 19000)]


def test_leading_index_marks_are_removed() -> None:  # (12) '03*' · "14'" · '05°'
    fields = parse(receipt(("03* 무지개 방울토마토9", "9,500", "1", "9,500"), ("14' 논산양촌상추", "1,180", "1", "1,180"), ("합계", "10,680")))
    assert [i.name for i in fields.items] == ["무지개 방울토마토9", "논산양촌상추"]


# ---------- 결제일시 ----------


def test_date_with_en_dash_and_glued_time() -> None:  # (09) [주 문]2024-09–1218:59
    assert parse(receipt("[주 문]2024-09–1218:59")).paid_at == datetime(2024, 9, 12, 18, 59, tzinfo=KST)


def test_korean_time_format() -> None:  # (44) 15시35분28
    assert parse(receipt("2010년 03월 04일 15시35분28")).paid_at == datetime(2010, 3, 4, 15, 35, 28, tzinfo=KST)


def test_notice_date_is_not_paid_at() -> None:  # (19) '2020년1월 15일(수)부터 전자영수증이 발급됩니다'
    assert parse(receipt("2020년1월 15일(수)부터", "전자영수증이 발급됩니다")).paid_at is None


def test_time_from_another_row_with_same_date() -> None:  # (07) 위에는 날짜만, 카드전표 쪽에 시각
    fields = parse(receipt("2021/10/31 김*숙", ("마늘빅프랑크", "1", "2,100"), "21/10/31 22:23:19"))
    assert fields.paid_at == datetime(2021, 10, 31, 22, 23, 19, tzinfo=KST)


# ---------- 가게명 ----------


def test_store_label_in_brackets() -> None:  # (13) [매장명] 카페보니또시당점
    assert parse(receipt("[영 수 증]", "[매장명] 카페보니또시당점")).store_name == "카페보니또시당점"


def test_store_skips_header_and_notice_rows() -> None:  # (12·15·35)
    fields = parse(receipt("영수증 미지참시 교환/환불 불가", "※정상상품에 한함, 30일 이내", ("상품명", "단가", "수량", "금액")))
    assert fields.store_name is None


def test_store_prefers_branch_row_over_notice() -> None:
    fields = parse(receipt("교환/환불 구매점에서 가능", "이마트 왕십리점 (02)2200-1234"))
    assert fields.store_name == "이마트 왕십리점"


def test_store_common_ocr_typo() -> None:  # (19) 백화점 → 백화정
    assert parse(receipt("현대백화정 킨텍스점")).store_name == "현대백화점 킨텍스점"


# ---------- 2026-11-29 추가 (같은 54장에서 남은 실패) ----------


def test_thousands_split_with_colon() -> None:  # (06) 27,000원 → '27:' + '000원', '합 계'가 두 줄로 갈라짐
    fields = parse(receipt(("이가탄에프캡슐", "27,000", "27,000"), ("일반의약품", "합", "27:", "000원"), ("계", "000원")))
    assert fields.total_amount == 27000


def test_total_from_tax_rows_when_total_row_missing() -> None:  # (36) 합계 줄이 잘린 사진: 과세 7,455 + 부가세 745
    fields = parse(receipt(("제품명", "수량", "금액"), ("파인트", "1", "8,200"), ("과세금액", "부가세", "7,455", "745")))
    assert fields.total_amount == 8200


def test_total_from_tax_rows_includes_tax_free_and_must_match_items() -> None:  # (31) 면세 + 과세 + 부가세
    rows = (("깐마늘", "4,960"), ("샴푸", "5,000"), ("면세 물품", "4,960"), ("과세 물품", "4,545"), ("부가세", "455"))
    assert parse(receipt(*rows)).total_amount == 9960
    # 품목 합과 안 맞으면(품목을 덜 읽음) 추측하지 않고 비워 둠
    assert parse(receipt(*rows[1:])).total_amount is None


def test_quantity_subtotal_misread_is_not_total() -> None:  # (54) '합계수량/금액'을 '합계수랑'으로 읽음
    fields = parse(
        receipt(
            ("크림소보로빵", "1", "1,500"),
            ("허니유자280ML", "2", "3,200"),
            ("합계수랑/금액", "3", "4,700"),
            ("해피포인트할인", "-700"),
            ("판촉/할인", "-320"),
            ("과세 매출", "3,345"),
            ("부가세", "335"),
            ("합", "계", "3,680"),
        )
    )
    assert fields.total_amount == 3680
    assert [i.amount for i in fields.items] == [1500, 3200, -700, -320]


# ---------- 2026-12-03 팀 재시험 ----------


def test_department_store_generic_venue_is_not_store_name() -> None:  # (22) 로고 '롯데'를 못 읽어 '백화점 본점'만 남음
    rows = ("나이키 스포츠", "FAN", "백화점 본점|백화점", "LOTTE DEPARTMENT STOAR", "롯데쇼핑(주) 본점", ("더고기일반미", "1", "6,000"))
    assert parse(receipt(*rows)).store_name == "롯데쇼핑(주) 본점"


def test_quantity_read_as_ge_and_name_on_row_above() -> None:  # (45) '16개'를 '16.게'·'15게'로 읽음, 이름은 윗줄
    fields = parse(
        receipt(
            "000001 A01 숙성삼겹살",
            ("19,000", "16.게", "0", "304,000"),
            "000002 A02 숙성목살",
            ("19,000", "15게", "0", "285,000"),
            ("합", "계", "589,000"),
        )
    )
    assert fields.items == [item("숙성삼겹살", 304000, 16, 19000), item("숙성목살", 285000, 15, 19000)]


def test_price_and_code_only_row_takes_name_from_row_above() -> None:  # (45) '7,000 000039 2 0 14,000'
    fields = parse(receipt("C04 물냉면", ("7,000 000039", "2", "0", "14,000"), ("합", "계", "14,000")))
    assert fields.items == [item("물냉면", 14000, 2, 7000)]


def test_noise_letter_after_quantity_word() -> None:  # (45) '19,000 15게 D 285,000' — 할인 칸 0을 D로 읽음
    fields = parse(receipt("000002 A02 숙성목살", ("19,000", "15게", "D", "285,000"), ("합", "계", "285,000")))
    assert fields.items == [item("숙성목살", 285000, 15, 19000)]
