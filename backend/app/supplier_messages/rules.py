"""Leitor por palavras-chave: funciona sem chave de API e é a régua do modelo de linguagem.

Só entende frases com um produto e uma data. O resto vira dúvida, de propósito.
"""

import re
from datetime import date, timedelta

from app.supplier_messages.reader import OpenLine, ReadResult
from app.supplier_messages.schemas import Change, Delivery, Kind, Reading, Rest

WEEKDAYS = ("segunda", "ter[çc]a", "quarta", "quinta", "sexta", "s[áa]bado", "domingo")
CANCELS = re.compile(r"cancel|n[ãa]o (vou|vamos|consigo|conseguimos) (mais )?entregar", re.I)
CONFIRMS = re.compile(r"confirmad|tudo certo|no prazo|obrigad", re.I)


def _dates(text: str, today: date) -> set[date]:
    found = set()
    for day, month in re.findall(r"\b(\d{1,2})/(\d{1,2})\b", text):
        try:
            found.add(date(today.year, int(month), int(day)))
        except ValueError:
            pass
    for number, name in enumerate(WEEKDAYS):
        if re.search(rf"\b{name}\b", text, re.I):
            found.add(today + timedelta(days=(number - today.weekday() - 1) % 7 + 1))
    if re.search(r"\bamanh[ãa]\b", text, re.I):
        found.add(today + timedelta(days=1))
    return found


class RuleReader:
    name = "regras"

    def read(self, text: str, lines: list[OpenLine], today: date) -> ReadResult:
        return ReadResult(self._read(text, lines, today))

    def _read(self, text: str, lines: list[OpenLine], today: date) -> Reading:
        unclear = Reading(kind=Kind.UNCLEAR, changes=[])
        products = {line["product_id"] for line in lines}
        dates = _dates(text, today)
        if not dates and CONFIRMS.search(text) and not CANCELS.search(text):
            return Reading(kind=Kind.NO_CHANGE, changes=[])
        if len(products) != 1 or len(dates) > 1:
            return unclear

        remaining = sum(line["quantity"] for line in lines)
        without_dates = re.sub(r"\d{1,2}/\d{1,2}", "", text)
        numbers = [int(n) for n in re.findall(r"\b\d+\b", without_dates)]
        if re.search(r"\bmetade\b", text, re.I) and remaining % 2 == 0:
            numbers.append(remaining // 2)
        if len(numbers) > 1:
            return unclear
        cancels = bool(CANCELS.search(text))
        if dates:
            quantity = numbers[0] if numbers else remaining
            if not 0 < quantity <= remaining:
                return unclear
            deliveries = [Delivery(expected_on=dates.pop(), quantity=quantity)]
        elif cancels and not numbers:
            quantity, deliveries = 0, []
        else:
            return unclear
        if quantity == remaining:
            rest = Rest.NONE
        else:
            rest = Rest.CANCELLED if cancels else Rest.NO_DATE
        change = Change(
            product_id=products.pop(), deliveries=deliveries, rest=rest, quote=text[:300]
        )
        return Reading(kind=Kind.CHANGE, changes=[change])
