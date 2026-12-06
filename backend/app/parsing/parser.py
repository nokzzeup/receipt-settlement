"""OCR 원문 → 영수증 필드 (규칙 기반, 담당: 이성민).

못 읽은 값은 None/빈 목록 → 사용자가 화면에서 채운다. 규칙을 바꾸면 dataset/ 정답 라벨로 전후를 잰다(npm run ocr:eval).
2026-11-28: 실제 영수증 54장 시험 결과(팀 평가)로 보강 — tests/test_parser_real_cases.py에 유형별로 남겨 둠

처리 순서
1. 박스를 행으로 묶는다 (rows.py). 숫자는 OCR이 흔히 틀리는 모양도 읽는다:
   ₩ → W·w·#·*, 쉼표 → 마침표('4.000'), 쉼표 뒤가 떨어진 '10, 100', 유니코드 마이너스(−)
2. 품목 구간: 머리글(상품명·단가·수량·금액 — 글자가 쪼개져도 됨) 다음 행부터, 합계·과세·부가세·결제 같은 요약 줄 전까지.
   '합계수량/금액'·'소계'·'총 품목 수량' 뒤에는 할인 줄(음수)만 품목으로 받는다 (GS25처럼 할인이 그 뒤에 찍히는 영수증)
3. 합계: 실제 낸 돈에 가까운 말부터 — 결제금액·받을금액·청구액 > 합계·총액 > 소계·'계'만 읽힌 줄 > 카드·현금.
   받은 돈·거스름·과세/부가세·할인 줄은 합계가 아님. 글자를 못 읽었으면 요약 구간에서 두 번 이상 나온 금액.
   그래도 없으면 면세 + 과세 + 부가세가 품목 합과 같을 때 그 금액 (합계 줄이 잘린 사진)
   합계 바로 뒤 카드할인(음수) + 그만큼 줄어든 금액이 있으면 그 금액이 실제 낸 돈 (이마트 결제대상금액)
4. 품목 한 줄: 오른쪽 끝 숫자들(최대 4개)에서 금액 = 마지막, 단가 × 수량 = 금액인 짝을 찾는다.
   수량 칸의 '1'을 '•·C·그'처럼 읽은 한 글자는 건너뛰고, '16개'도 수량으로 읽는다.
   이름은 윗줄에 있고 이 줄은 바코드·상품코드뿐인 영수증(이마트·편의점)은 윗줄 이름을 쓴다
5. 품목 정리: 0원 줄 제외, 합계와 같은 금액 줄(못 읽은 '총구매액')은 다른 품목이 있으면 제외,
   품목 합이 합계와 같아진 뒤에 남은 양수 줄 몇 개(못 읽은 과세·부가세 줄)는 버림
6. 가게명: '상호:·[매장명]' 표시 > 위쪽 행 중 브랜드·'○○점' 같은 이름 > 안내문·머리글이 아닌 첫 행
7. 결제일시: 날짜가 있는 첫 행 ('부터·까지·유효기간' 같은 안내문 날짜는 제외).
   그 행에 시각이 없으면 같은 날짜가 찍힌 다른 행(카드전표 등)이나 '거래시간' 행의 시각
"""

import re
from collections import Counter
from datetime import datetime

from app.core.timezone import KST
from app.ocr.schemas import OcrRawResult
from app.parsing.rows import Row, Token, group_rows
from app.parsing.schemas import ReceiptFields, ReceiptItem

# ---------- 숫자 ----------

_DASHES = str.maketrans({"−": "-", "–": "-", "—": "-", "‐": "-", "‑": "-", "－": "-"})
# 금액: 세 자리마다 쉼표(OCR이 마침표로 읽기도 함) 또는 숫자만. '0.350' 같은 소수는 금액으로 안 봄
_NUMBER = re.compile(r"-?(?:[1-9]\d{0,2}(?:[,.]\d{3})+|\d+)")
# 금액 앞 ₩를 OCR이 W·w·#·*·\ 로 읽음 (₩21,000 → W21,000)
_CURRENCY = "₩￦Ww#*\\"
# 숫자만 있어도 금액이 아닌 것: 0으로 시작하는 4자리 이상(상품코드 000191), 8자리 이상(바코드·승인번호)
_CODE_NUMBER = re.compile(r"0\d{3,}|\d{8,}")
_QUANTITY_TOKEN = re.compile(r"(\d{1,3})\.?[개게]")  # '16개' (OCR이 '16.게'·'15게'로도 읽음)
_SPLIT_THOUSANDS_HEAD = re.compile(r"-?\d{1,3}[,.:;]")  # 쉼표를 마침표·쌍점으로 읽기도 함 (27,000원 → '27:' + '000원')
_SPLIT_THOUSANDS_TAIL = re.compile(r"\d{3}원?")


def parse_int(token: str) -> int | None:
    """'1,200' · '1.200' · '1200원' · 'W1,200' · '-500' · '−500' → int. 숫자만으로 된 토큰이 아니면 None"""
    text = token.strip().translate(_DASHES).removesuffix("원")
    if len(text) > 1 and text[0] in _CURRENCY:
        rest = text[1:]
        if _NUMBER.fullmatch(rest) and ("," in rest or "." in rest or len(rest) >= 3):
            text = rest
    if not _NUMBER.fullmatch(text) or _CODE_NUMBER.fullmatch(text.lstrip("-")):
        return None
    return int(re.sub(r"[,.]", "", text))


def _tokens(row: Row) -> list[Token]:
    """행의 토큰. OCR이 '10,100'을 '10,' + '100'으로 나눈 것은 다시 붙인다"""
    merged: list[Token] = []
    for token in row.tokens():
        if merged and _SPLIT_THOUSANDS_HEAD.fullmatch(merged[-1].text) and _SPLIT_THOUSANDS_TAIL.fullmatch(token.text):
            merged[-1] = Token(merged[-1].text[:-1] + "," + token.text, (merged[-1].center_x + token.center_x) / 2)
        else:
            merged.append(token)
    return merged


def _row_numbers(row: Row) -> list[int]:
    return [n for t in _tokens(row) if (n := parse_int(t.text)) is not None]


def _compact(text: str) -> str:
    """공백·기호를 뺀 글자 (OCR이 '합"계:'처럼 기호를 끼워 넣음)"""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", text)


def _label(row: Row) -> str:
    """행에서 금액 토큰을 뺀 글자 (공백·기호 없이)"""
    return _compact("".join(t.text for t in _tokens(row) if parse_int(t.text) is None))


# ---------- 줄 종류 ----------

# 합계 후보. 앞 묶음일수록 '실제로 낸 돈'에 가깝다
_PAID_WORDS = ("결제금액", "결제대상", "받을금액", "청구금액", "청구액", "실결제", "결제합계", "결제액", "총결제")
_SUM_WORDS = ("합계", "총액", "총금액", "판매금액", "총구매액", "구매금액", "총계", "TOTAL")
_SUBTOTAL_WORDS = ("소계", "SUBTOTAL")
_PAYMENT_WORDS = ("카드결제", "신용카드", "현금", "결제", "카드")
# 합계가 아닌 금액 줄 (세금·할인·받은 돈·거스름·포인트·번호)
_NOT_TOTAL = (
    "과세", "면세", "부가", "공급가", "관세", "가액", "세액", "할인", "에누리", "쿠폰", "봉사료", "거스름", "잔돈",
    "받은", "내신", "포인트", "적립", "잔액", "잔여", "수량", "합계수", "보증금", "번호", "승인",
)  # fmt: skip
# 품목 구간을 끝내는 요약 줄. 그중 '소계'류 뒤에는 할인 줄만 받는다
_SOFT_END = ("합계수",  # 합계수량/금액 (OCR이 '합계수랑'으로도 읽음)
 "소계", "총품목", "품목수량", "SUBTOTAL")
_HARD_END = (
    "합계", "총액", "총금액", "판매금액", "총구매액", "구매금액", "총계", "과세", "면세", "부가", "공급가", "관세",
    "결제", "받을금액", "받은", "청구", "TOTAL",
)  # fmt: skip
# '합'을 못 읽고 '계'만 남은 합계 줄 ('계', '앞계')
_LONE_TOTAL = re.compile(r"[가-힣]{0,2}계")
# 품목 구간 안에 있어도 품목이 아닌 줄 (할인처럼 음수 금액인 줄은 이 말이 있어도 품목으로 남긴다)
_NOT_ITEM = ("승인", "카드번호", "일시불", "할부", "가맹점", "사업자", "적립", "회원", "멤버십", "현금영수증", "주문금액", "잔액")
_TAX_WORDS = ("과세", "면세", "부가", "공급가", "관세", "가액", "세액")
_DISCOUNT = ("할인", "에누리", "쿠폰")


def _total_tier(label: str) -> int:
    """합계 후보 우선순위. 0 = 합계 아님"""
    upper = label.upper()
    if not label or any(word in label for word in _NOT_TOTAL):
        return 0
    if any(word in label for word in _PAID_WORDS):
        return 4
    if any(word in upper for word in _SUM_WORDS):
        return 3
    if any(word in upper for word in _SUBTOTAL_WORDS) or _LONE_TOTAL.fullmatch(label):
        return 2
    if any(word in label for word in _PAYMENT_WORDS):
        return 1
    return 0


def _end_kind(label: str) -> str | None:
    """품목 구간을 끝내는 줄이면 'soft'(뒤에 할인 줄만 받음) / 'hard', 아니면 None"""
    upper = label.upper()
    if any(word in upper for word in _SOFT_END):
        return "soft"
    if any(word in upper for word in _HARD_END) or _LONE_TOTAL.fullmatch(label):
        return "hard"
    return None


# ---------- 결제일시 ----------

# 날짜. OCR이 날짜와 시각 사이 공백을 빼먹은 경우("2026.09.3018:42")도 일(日)을 두 자리로 끊어서 읽는다
_DATE = re.compile(
    r"(?<!\d)(20\d{2}|\d{2})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{2}(?=\d{1,2}\s*:\s*\d{2})|\d{1,2}(?!\d))"
)
# '2013년01월22일'의 '월'을 못 읽은 경우
_DATE_NO_MONTH_MARK = re.compile(r"(?<!\d)(20\d{2})\s*년\s*(\d{2})(\d{2})\s*일")
_TIME = re.compile(r"(?<!\d)([01]?\d|2[0-3])\s*:\s*([0-5]\d)(?:\s*:\s*([0-5]\d))?(?!\d)")
_TIME_KO = re.compile(r"(?<!\d)([01]?\d|2[0-3])\s*시\s*([0-5]?\d)\s*분(?:\s*([0-5]?\d))?")
# 결제일이 아닌 날짜가 있는 안내문 ('2020년 1월 15일부터 전자영수증 발급', '유효기간')
_NOTICE_DATE = ("부터", "까지", "유효", "기간", "만료", "이내")
_TIME_LABELS = ("거래시간", "판매시간", "결제시간", "승인시간", "승인일시", "거래일시")


def _dates_in(text: str) -> list[tuple[int, int, int, int]]:
    """(년, 월, 일, 날짜가 끝난 위치) 목록"""
    found = []
    for pattern in (_DATE, _DATE_NO_MONTH_MARK):
        for match in pattern.finditer(text):
            year, month, day = (int(g) for g in match.groups())
            found.append((year + 2000 if year < 100 else year, month, day, match.end()))
    return sorted(found, key=lambda d: d[3])


def _time_in(text: str) -> tuple[int, int, int] | None:
    for pattern in (_TIME, _TIME_KO):
        if match := pattern.search(text):
            return int(match.group(1)), int(match.group(2)), int(match.group(3) or 0)
    return None


def _find_paid_at(rows: list[Row]) -> datetime | None:
    texts = [row.text.translate(_DASHES) for row in rows]
    for index, text in enumerate(texts):
        if any(word in _compact(text) for word in _NOTICE_DATE):
            continue
        for year, month, day, end in _dates_in(text):
            try:
                datetime(year, month, day)
            except ValueError:
                continue  # 13월 같은 값 → 날짜가 아님
            clock = _time_in(text[end:]) or _time_elsewhere(texts, index, (year, month, day))
            hour, minute, second = clock or (0, 0, 0)
            return datetime(year, month, day, hour, minute, second, tzinfo=KST)
    return None


def _time_elsewhere(texts: list[str], date_index: int, date: tuple[int, int, int]) -> tuple[int, int, int] | None:
    """날짜 행에 시각이 없을 때: 같은 날짜가 다시 찍힌 행(카드전표 등)의 시각 → '거래시간' 같은 행의 시각"""
    for index, text in enumerate(texts):
        if index == date_index:
            continue
        for year, month, day, end in _dates_in(text):
            if (year, month, day) == date and (clock := _time_in(text[end:])):
                return clock
    for text in texts:
        if any(label in _compact(text) for label in _TIME_LABELS) and (clock := _time_in(text)):
            return clock
    return None


# ---------- 가게명 ----------

_NOT_STORE = (
    "영수증", "매출전표", "고객용", "가맹점용", "재발행", "사업자", "대표", "TEL", "전화", "주소", "교환", "환불", "지참",
    "정상상품", "이내", "감사", "상품명", "품명", "단가", "수량", "금액", "메뉴", "소득공제", "지출증빙", "WWW", "HTTP",
    "POS", "주문번호", "테이블",
)  # fmt: skip
_BRANDS = (
    "GS25", "CU", "세븐일레븐", "이마트", "EMART", "홈플러스", "롯데마트", "트레이더스", "TRADERS", "코스트코", "다이소",
    "올리브영", "스타벅스", "STARBUCKS", "투썸", "이디야", "할리스", "HOLLYS", "파리바게뜨", "뚜레쥬르", "배스킨",
    "BASKIN", "맥도날드", "버거킹", "롯데", "신세계", "SHINSEGAE", "백화점", "HYUNDAI", "LOTTE", "갤러리아",
)  # fmt: skip
_STORE_SUFFIX = re.compile(r"(점|마트|약국|식당|카페|커피|편의점|서점|서적|문고|상회|마켓|베이커리|치킨|피자|분식)$")
_STORE_SEARCH_ROWS = 8
# 이 말만 있는 줄은 가게 이름이 아님 (로고 '롯데'를 못 읽어서 '백화점 본점'만 남은 줄 등)
_GENERIC_VENUE = re.compile(r"백화점|본점|지점|매장|DEPARTMENT|STORE", re.IGNORECASE)
# "상호: 행복마트" / "[매장명] 행복마트" 처럼 가게 이름을 직접 표시한 줄
# (표시 뒤에 ':'·괄호·공백이 있어야 함 → "상호저축은행" 같은 이름을 잘못 자르지 않게)
_STORE_LABEL = re.compile(
    r"^\s*[\[(<【]?\s*(?:상\s*호\s*명?|가\s*맹\s*점\s*명|매\s*장\s*명|점\s*포\s*명|상\s*점\s*명)\s*[\])>】]?"
    r"(?:\s*[:：]\s*|\s+|(?<=[\])>】]))(?P<name>.+)$"
)
# 가게명 뒤에 붙어 찍힌 전화번호 ('T:1522-3232', '(02)2200-1234', '02-363-9807')
_TRAILING_PHONE = re.compile(r"\s*(?:T\s*[.:]?|TEL\s*[.:]?)?\s*\(?\d{2,4}\)?[-\s.]?\d{3,4}-\d{4}\s*$", re.IGNORECASE)
_STORE_TYPOS = {"백화정": "백화점"}


def _clean_store(text: str) -> str:
    name = _TRAILING_PHONE.sub("", text).strip()
    for wrong, right in _STORE_TYPOS.items():
        name = name.replace(wrong, right)
    return name[:100]


def _find_store_name(rows: list[Row]) -> str | None:
    for row in rows:
        if (match := _STORE_LABEL.match(row.text)) and sum(ch.isalpha() for ch in match["name"]) >= 2:
            return _clean_store(match["name"])
    best: tuple[int, str] | None = None
    for row in rows[:_STORE_SEARCH_ROWS]:
        name = _clean_store(row.text)
        upper = _compact(name).upper()
        if (
            any(word in upper for word in _NOT_STORE)
            or "※" in name
            or _DATE.search(name.translate(_DASHES))
            or sum(ch.isalpha() for ch in name) < 2
            or len(_GENERIC_VENUE.sub("", _compact(name))) < 2
        ):
            continue
        score = 2 * any(brand in upper for brand in _BRANDS) + bool(_STORE_SUFFIX.search(_compact(name)))
        if best is None or score > best[0]:
            best = (score, name)
    return best[1] if best else None


# ---------- 합계 ----------


def _find_total(rows: list[Row], start: int, end: int) -> tuple[int | None, int | None, list[int]]:
    """(합계, 합계 행 번호, 합계 뒤 할인 행 번호들)"""
    best: tuple[int, int, int] | None = None  # (우선순위, 행 번호, 금액)
    for index in range(start, len(rows)):
        tier = _total_tier(_label(rows[index]))
        numbers = _row_numbers(rows[index])
        if tier and numbers and numbers[-1] > 0 and (best is None or tier > best[0]):
            best = (tier, index, numbers[-1])
    if best is None:
        amount = _repeated_amount(rows[start:])
        return amount, None, []
    _, index, amount = best
    if before := _discounts_before(rows, index, amount):
        return amount, index, before
    return _after_discount(rows, index, amount)


def _discounts_before(rows: list[Row], index: int, amount: int) -> list[int]:
    """'합계 25,400 → 행사할인 -1,000 → 결제금액 24,400'처럼 합계와 결제금액 사이의 할인 줄 (품목에 넣어야 합이 맞음)"""
    negatives: list[int] = []
    for prev in range(index - 1, max(index - 7, -1), -1):
        label, numbers = _label(rows[prev]), _row_numbers(rows[prev])
        if not numbers or any(word in label for word in _TAX_WORDS):
            continue
        if numbers[-1] < 0:
            negatives.append(prev)
        elif _total_tier(label) >= 2 and negatives:
            discount = sum(_row_numbers(rows[i])[-1] for i in negatives)
            return sorted(negatives) if numbers[-1] + discount == amount else []
    return []


def _repeated_amount(rows: list[Row]) -> int | None:
    """합계 글자를 못 읽었을 때: 두 번 이상 나온 금액 중 가장 큰 것 (합계는 결제금액·카드 줄에 반복해서 찍힘)"""
    counts = Counter(
        numbers[-1]
        for row in rows
        if (numbers := _row_numbers(row)) and numbers[-1] >= 100 and not any(w in _label(row) for w in _NOT_TOTAL)
    )
    repeated = [amount for amount, count in counts.items() if count >= 2]
    return max(repeated) if repeated else None


def _total_from_tax(rows: list[Row], start: int, items: list[ReceiptItem]) -> int | None:
    """합계 줄을 못 읽었을 때(잘린 사진 등): 면세 + 과세 + 부가세가 품목 합과 같으면 그 금액. 안 맞으면 추측하지 않음"""
    parts: dict[str, int] = {}
    for row in rows[start:]:
        label, numbers = _label(row), [n for n in _row_numbers(row) if n > 0]
        if not numbers:
            continue
        if "과세" in label and "부가" in label and len(numbers) >= 2:  # '과세금액 부가세 7,455 745' 한 줄
            parts.setdefault("taxed", numbers[-2])
            parts.setdefault("vat", numbers[-1])
        elif "면세" in label:
            parts.setdefault("free", numbers[-1])
        elif "과세" in label:
            parts.setdefault("taxed", numbers[-1])
        elif "부가" in label:
            parts.setdefault("vat", numbers[-1])
    if "taxed" not in parts or "vat" not in parts:
        return None
    total = sum(parts.values())
    return total if items and sum(item.amount for item in items) == total else None


def _after_discount(rows: list[Row], index: int, amount: int) -> tuple[int, int, list[int]]:
    """합계 바로 뒤 '카드할인 -5,000' + 줄어든 금액(결제대상금액)이 있으면 그 금액이 실제 낸 돈"""
    discount_rows: list[int] = []
    adjusted = amount
    for next_index in range(index + 1, min(index + 5, len(rows))):
        numbers = _row_numbers(rows[next_index])
        if not numbers or any(word in _label(rows[next_index]) for word in _TAX_WORDS):
            continue
        if numbers[-1] < 0:
            discount_rows.append(next_index)
            adjusted += numbers[-1]
        elif discount_rows and numbers[-1] == adjusted:
            return adjusted, next_index, discount_rows
    return amount, index, []


# ---------- 품목 ----------

_HEADER_WORDS = ("수량", "단가", "금액", "품명", "상품", "메뉴", "품목")
_LEADING_INDEX = re.compile(r"^\(?\d{1,3}[).*°'’`\-]?\s+|^0\d{1,2}[).*°'’`\-]?(?=[^\d\s,.])|^[*·•]\s+")
_LEADING_CODE = re.compile(r"^(?:0\d{3,}|\d{8,}|[A-Z]\d{2,3})\s+")  # 상품코드(000001)·바코드·메뉴코드(A01)
_CODE_ONLY = re.compile(r"[\d*\-.,\s#xX]+|[A-Za-z]?\d{7,}[A-Za-z]?")


def _is_header(row: Row) -> bool:
    """상품명·단가·수량·금액 머리글 (OCR이 '금 액'처럼 쪼개도 됨). 숫자가 있는 줄('총 품목 수량 12')은 아님"""
    compact = _compact(row.text)
    return not _row_numbers(row) and sum(word in compact for word in _HEADER_WORDS) >= 2


def _items_start(rows: list[Row]) -> tuple[int, bool]:
    """(품목이 시작하는 행, 머리글이 있었는지)"""
    for index, row in enumerate(rows):
        if _is_header(row):
            return index + 1, True
    # 머리글이 없으면 날짜 행 다음부터 (가게 정보·주소 줄을 품목으로 오인하지 않게)
    return next((i + 1 for i, row in enumerate(rows) if _dates_in(row.text.translate(_DASHES))), 0), False


def _items_end(rows: list[Row], start: int) -> int:
    for index in range(start, len(rows)):
        if _end_kind(_label(rows[index])) == "hard":
            return index
    return len(rows)


def _split_numbers(tokens: list[Token]) -> tuple[list[Token], list[int | None]]:
    """(이름 토큰, 오른쪽 끝 숫자들 — 최대 4개). 숫자 사이에 낀 한 글자는 None (수량 '1'을 '•·C·그'로 읽은 것)"""
    values: list[int | None] = []
    split = len(tokens)
    while split > 0 and sum(v is not None for v in values) < 4:
        text = tokens[split - 1].text
        number = parse_int(text)
        if number is None and (quantity := _QUANTITY_TOKEN.fullmatch(text)):
            number = int(quantity.group(1))
        if number is not None:
            values.insert(0, number)
        elif len(text) == 1 and values and split > 1 and (
            parse_int(before := tokens[split - 2].text) is not None or _QUANTITY_TOKEN.fullmatch(before)
        ):
            values.insert(0, None)
        else:
            break
        split -= 1
    return tokens[:split], values


def _assign(values: list[int | None]) -> dict[str, int]:
    """숫자들 → 금액·수량·단가. 금액 = 마지막 숫자, 단가 × 수량 = 금액인 짝을 찾는다"""
    numbers = [v for v in values if v is not None]
    if not numbers:
        return {}
    amount = numbers[-1]
    result = {"amount": amount}
    rest = [n for n in numbers[:-1] if n != 0]
    for i, a in enumerate(rest):
        for b in rest[i + 1 :]:
            if amount and abs(a) * abs(b) == abs(amount):
                quantity, unit = sorted((abs(a), abs(b)))
                if quantity <= 999:
                    return {**result, "quantity": quantity, "unit_price": unit}
    if amount in rest:
        return {**result, "unit_price": amount}
    if rest and amount:
        a = abs(rest[-1])
        if 0 < a <= 99 and amount % a == 0:
            return {**result, "quantity": a, "unit_price": amount // a}
        if a > 0 and amount % a == 0 and (None in values or abs(amount) // a <= 99):
            return {**result, "unit_price": a, "quantity": abs(amount) // a}
    return result


def _clean_name(parts: list[str]) -> str:
    name = " ".join(parts).strip()
    for _ in range(3):  # '000001 A01 숙성삼겹살'처럼 앞 번호·코드가 여러 개
        name = _LEADING_CODE.sub("", _LEADING_INDEX.sub("", name)).strip()
    return name


def _make_item(name: str, values: dict[str, int]) -> ReceiptItem:
    amount = values["amount"]
    quantity = values.get("quantity", 1) or 1
    if amount < 0 or any(word in name for word in _DISCOUNT):
        # 할인·보증금 환급 줄: 음수 금액, 단가는 비움 (화면에서 수량 × 단가로 다시 계산하지 않게)
        return ReceiptItem(name=name, quantity=quantity if amount < 0 else 1, unit_price=None, amount=-abs(amount))
    return ReceiptItem(name=name, quantity=quantity, unit_price=values.get("unit_price"), amount=amount)


def _find_items(rows: list[Row], start: int, end: int, has_header: bool) -> list[ReceiptItem]:
    items: list[ReceiptItem] = []
    pending_name = ""  # 이름만 있고 숫자는 다음 행에 찍히는 영수증 대비
    after_subtotal = False
    for row in rows[start:end]:
        label = _label(row)
        if _end_kind(label) == "soft":
            after_subtotal = True
            pending_name = ""
            continue
        name_tokens, values = _split_numbers(_tokens(row))
        numbers = [v for v in values if v is not None]
        if not numbers:
            name = _clean_name([t.text for t in name_tokens])
            if name and not _CODE_ONLY.fullmatch(name) and not any(w in label for w in _NOT_ITEM):
                pending_name = name
            continue
        amount = numbers[-1]
        negative_line = amount < 0 and not any(word in label for word in _TAX_WORDS)
        if (after_subtotal and not negative_line) or (not negative_line and any(w in label for w in _NOT_ITEM)):
            pending_name = ""
            continue
        if amount == 0:
            continue  # 0원 줄 (맛 선택·옵션)
        if not has_header and abs(amount) < 100 and "," not in row.text:
            continue  # 머리글 없이 작은 숫자 하나뿐인 줄(주소 번지 등)은 품목으로 안 봄
        name = _clean_name([t.text for t in name_tokens])
        if not name or _CODE_ONLY.fullmatch(name):
            name = pending_name or name  # 바코드 줄 → 윗줄 이름. 윗줄이 없으면 코드라도 남김
        pending_name = ""
        if name:
            items.append(_make_item(name[:200], _assign(values)))
    return items


def _drop_summary_rows(items: list[ReceiptItem], total: int | None) -> list[ReceiptItem]:
    if total is None or len(items) < 2:
        return items
    # 못 읽은 '총구매액' 줄: 금액이 합계와 같은데 앞에 다른 품목이 있음
    kept = [items[0]] + [it for it in items[1:] if it.amount != total]
    # 품목 합이 합계가 된 뒤에 남은 양수 줄 몇 개 = 못 읽은 과세·부가세 줄
    running = 0
    for index, it in enumerate(kept):
        running += it.amount
        rest = kept[index + 1 :]
        if running == total and rest and len(rest) <= 3 and all(r.amount > 0 for r in rest):
            return kept[: index + 1]
    return kept


def parse(raw: OcrRawResult) -> ReceiptFields:
    """OCR 원문 → 영수증 필드. 읽지 못한 값은 None / 빈 목록.

    MockOcrEngine 샘플로 바로 확인: parse(MockOcrEngine().recognize(b""))
    """
    rows = group_rows(raw)
    start, has_header = _items_start(rows)
    end = _items_end(rows, start)
    total, _, discount_rows = _find_total(rows, start, end)
    items = _find_items(rows, start, end, has_header)
    for index in discount_rows:  # 합계 뒤 카드할인
        name = _clean_name([t.text for t in _split_numbers(_tokens(rows[index]))[0]])
        items.append(_make_item(name if name and not _CODE_ONLY.fullmatch(name) else "할인", {"amount": _row_numbers(rows[index])[-1]}))
    if total is None:
        total = _total_from_tax(rows, start, items)
    return ReceiptFields(
        store_name=_find_store_name(rows),
        paid_at=_find_paid_at(rows),
        total_amount=total,
        items=_drop_summary_rows(items, total),
    )
