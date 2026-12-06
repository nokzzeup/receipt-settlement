"""품목명 → 계정과목 자동 분류 + 수정 학습.

고르는 순서 (먼저 걸리는 것으로 정함)
1. 조직 규칙, 이름이 똑같은 것   — 사용자가 고쳐준 결과. 같은 이름에 여러 계정과목이면 많이 고른 쪽, 같으면 최근 것
2. 조직 규칙, 이름에 들어 있는 것 — 키워드 3글자 이상만 (짧은 이름 하나로 엉뚱한 품목까지 끌려가는 것 방지)
3. 기본 규칙(defaults.py)        — 긴 키워드 우선. 그 묶음에 맞는 계정과목이 조직에 없으면 다음 키워드
   식당 영수증의 음료·술(간식·음료 키워드)은 식비로 본다 (식사에 딸린 것)
4. 가게 종류(defaults.STORE_KEYWORDS) — 카페·편의점 → 간식·음료, 식당 → 식비 … 마트·백화점은 안 씀
5. 못 고르면 None (미분류 → 사용자가 고름)
할인·보증금 환급처럼 금액이 음수인 줄은 바로 윗 품목의 계정과목을 따른다 (classify_items)

학습: 사용자가 직접 고른(MANUAL) 품목을 조직 규칙으로 저장한다. 임시 저장 때 규칙을 만들어(hit_count 0)
다음 영수증부터 바로 반영하고, 횟수(hit_count + 1)는 제출 때만 센다 — 여러 번 저장해도 횟수가 안 부풀게.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

import re
import unicodedata

from app.classify.defaults import DEFAULT_GROUPS, STORE_KEYWORDS, STORE_MIXED, DefaultGroup
from app.classify.normalize import normalize_name
from app.models import Category, CategorySource, ExpenseItem, MappingRule

MIN_KEYWORD_LENGTH = 2  # 이보다 짧은 이름은 규칙으로 저장·비교하지 않음
MIN_CONTAINED_RULE_LENGTH = 3  # 조직 규칙을 '들어 있음'으로 쓸 때 최소 길이
MAX_KEYWORD_LENGTH = 100  # MappingRule.keyword 컬럼 길이
_OLDEST = datetime.min.replace(tzinfo=UTC)


@dataclass(frozen=True)
class CategoryRef:
    id: int
    name: str


@dataclass(frozen=True)
class LearnedRule:
    keyword: str  # normalize_name() 결과
    category_id: int
    hit_count: int
    updated_at: datetime | None = None
    id: int = 0


class Classifier:
    """한 조직의 계정과목·규칙으로 만든 분류기 (DB 없이 동작 → 단위 테스트 가능)"""

    def __init__(self, categories: Sequence[CategoryRef], rules: Sequence[LearnedRule] = ()) -> None:
        category_ids = {c.id for c in categories}
        # 많이 고른 것 → 최근 것 순. 다른 조직·지워진 계정과목을 가리키는 규칙은 무시
        self._rules = sorted(
            (r for r in rules if r.category_id in category_ids and len(r.keyword) >= MIN_KEYWORD_LENGTH),
            key=lambda r: (r.hit_count, r.updated_at or _OLDEST, r.id),
            reverse=True,
        )
        self._group_category = {
            group.key: category_id
            for group in DEFAULT_GROUPS
            if (category_id := _category_for_group(group, categories)) is not None
        }
        # (키워드, 묶음) — 긴 키워드 먼저. 같은 길이면 DEFAULT_GROUPS 순서
        self._keywords = sorted(
            (
                (keyword, group.key)
                for group in DEFAULT_GROUPS
                for keyword in {normalize_name(k) for k in group.keywords}
                if len(keyword) >= MIN_KEYWORD_LENGTH
            ),
            key=lambda pair: -len(pair[0]),
        )

    def classify(self, name: str, store_name: str | None = None) -> int | None:
        normalized = normalize_name(name)
        store_group = _store_group(store_name)
        if len(normalized) < MIN_KEYWORD_LENGTH:
            return self._group_category.get(store_group) if store_group else None
        for rule in self._rules:
            if rule.keyword == normalized:
                return rule.category_id
        contained = [
            r for r in self._rules if len(r.keyword) >= MIN_CONTAINED_RULE_LENGTH and r.keyword in normalized
        ]
        if contained:
            # 긴 키워드가 더 구체적. 같은 길이면 이미 정렬된 순서(많이 고른 것)대로
            return max(contained, key=lambda r: len(r.keyword)).category_id
        for keyword, group_key in self._keywords:
            if keyword in normalized and group_key in self._group_category:
                if group_key == "snack" and store_group == "food" and "food" in self._group_category:
                    return self._group_category["food"]  # 식당에서 시킨 음료·술은 식사에 딸린 것
                return self._group_category[group_key]
        return self._group_category.get(store_group) if store_group else None

    def classify_items(self, items: Sequence[tuple[str, int]], store_name: str | None = None) -> list[int | None]:
        """(품목명, 금액) 목록 → 계정과목. 음수 금액(할인·보증금 환급)은 바로 윗 품목을 따른다"""
        result: list[int | None] = []
        for name, amount in items:
            if amount < 0 and result and result[-1] is not None:
                result.append(result[-1])
            else:
                result.append(self.classify(name, store_name))
        return result


def _store_key(text: str) -> str:
    return re.sub(r"[^a-z0-9가-힣]", "", unicodedata.normalize("NFKC", text).lower())


_STORE_KEYWORDS = [(_store_key(k), group) for group, words in STORE_KEYWORDS.items() for k in words]
_STORE_MIXED = [_store_key(k) for k in STORE_MIXED]


def _store_group(store_name: str | None) -> str | None:
    """가게 이름 → 묶음 key. 마트·백화점처럼 여러 종류를 파는 곳이 더 길게 걸리면 None"""
    if not store_name:
        return None
    key = _store_key(store_name)
    best = max(((len(k), g) for k, g in _STORE_KEYWORDS if k in key), default=None)
    mixed = max((len(k) for k in _STORE_MIXED if k in key), default=0)
    return best[1] if best and best[0] > mixed else None


def _category_for_group(group: DefaultGroup, categories: Sequence[CategoryRef]) -> int | None:
    """이름이 묶음 낱말과 똑같은 계정과목 → 낱말이 들어 있는 계정과목(먼저 만든 것) 순"""
    aliases = [normalize_name(a) for a in group.aliases]
    normalized = [(c, normalize_name(c.name)) for c in sorted(categories, key=lambda c: c.id)]
    for category, name in normalized:
        if name in aliases:
            return category.id
    for category, name in normalized:
        if any(alias in name for alias in aliases):
            return category.id
    return None


# ---------- DB ----------


def load_classifier(db: Session, organization_id: int) -> Classifier:
    categories = [
        CategoryRef(id=row.id, name=row.name)
        for row in db.execute(select(Category.id, Category.name).where(Category.organization_id == organization_id))
    ]
    rules = [
        LearnedRule(
            keyword=row.keyword, category_id=row.category_id, hit_count=row.hit_count, updated_at=row.updated_at, id=row.id
        )
        for row in db.execute(
            select(
                MappingRule.id, MappingRule.keyword, MappingRule.category_id, MappingRule.hit_count, MappingRule.updated_at
            ).where(MappingRule.organization_id == organization_id, MappingRule.category_id.is_not(None))
        )
    ]
    return Classifier(categories, rules)


def classify_names(
    db: Session, organization_id: int, names: Sequence[str], amounts: Sequence[int] | None = None, store_name: str | None = None
) -> list[int | None]:
    if not names:
        return []
    classifier = load_classifier(db, organization_id)
    return classifier.classify_items(list(zip(names, amounts or [0] * len(names), strict=True)), store_name)


def learn_from_items(db: Session, organization_id: int, items: Iterable[ExpenseItem], count: bool = True) -> None:
    """사용자가 직접 고른 품목 → 조직 규칙 생성/hit_count + 1 (한 지출 안의 같은 품목은 한 번만). commit은 호출한 쪽에서

    count=False(임시 저장): 없는 규칙만 hit_count 0으로 만든다 → 다음 영수증부터 바로 쓰이고, 횟수는 제출 때만 늘어남
    """
    pairs = {
        (keyword, item.category_id)
        for item in items
        if item.category_source == CategorySource.MANUAL
        and item.category_id is not None
        and MIN_KEYWORD_LENGTH <= len(keyword := normalize_name(item.name)) <= MAX_KEYWORD_LENGTH
    }
    for keyword, category_id in sorted(pairs):
        rule = db.scalar(
            select(MappingRule).where(
                MappingRule.organization_id == organization_id,
                MappingRule.keyword == keyword,
                MappingRule.category_id == category_id,
            )
        )
        if rule is None:
            db.add(
                MappingRule(organization_id=organization_id, keyword=keyword, category_id=category_id, hit_count=int(count))
            )
        elif count:
            rule.hit_count += 1
