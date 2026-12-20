"""Подготовка учебной заявки. Все денежные величины храним в копейках."""

import csv
import json
from pathlib import Path


OFFER_FIELDS = (
    "supplierName", "supplierSku", "unitPriceKopecks", "lineTotalKopecks", "shippingEta"
)


def validate(order: dict) -> None:
    items = order["items"]
    if len(items) != order["totalCount"] or len({i["id"] for i in items}) != len(items):
        raise ValueError("Проверьте количество строк и уникальность их номеров")
    if order["currency"] != "RUB":
        raise ValueError("Учебный счёт выставляется в рублях")

    total = matched = 0
    for item in items:
        number = item["id"]
        qty = item["quantity"]
        if type(qty) is not int or qty <= 0:
            raise ValueError(f"Строка {number} — некорректное количество")
        if item["status"] == "pending":
            if any(item[key] is not None for key in OFFER_FIELDS):
                raise ValueError(f"Строка {number} — товар ещё не подобран")
            continue
        if item["status"] != "matched" or not item["supplierName"]:
            raise ValueError(f"Строка {number} — некорректное предложение")
        unit_price = item["unitPriceKopecks"]
        amount = item["lineTotalKopecks"]
        if type(unit_price) is not int or unit_price < 0 or type(amount) is not int:
            raise ValueError(f"Строка {number} — цена и сумма нужны в целых копейках")
        if qty * unit_price != amount:
            raise ValueError(f"Строка {number} — цена и количество не дают указанную сумму")
        total += amount
        matched += 1
    if matched != order["processedCount"] or total != order["totalKopecks"]:
        raise ValueError("Сводка заявки не совпадает с позициями")


def load_order(folder: Path) -> dict:
    order = json.loads((folder / "order.json").read_text(encoding="utf-8-sig"))
    validate(order)
    with (folder / "positions.csv").open(encoding="utf-8-sig", newline="") as stream:
        actual = list(csv.DictReader(stream))
    expected = [
        {key: "" if value is None else str(value) for key, value in item.items()}
        for item in order["items"]
    ]
    if expected != actual:
        raise ValueError("Позиции в CSV и JSON различаются")
    return order


def prepare(order: dict) -> dict:
    """Ранние стадии — снимки первых 0 и 7 предложений без выданного счёта."""
    validate(order)
    if not order["invoice"]["isTraining"] or not order["payer"]["isFictional"]:
        raise ValueError("Для публичного демо допускаются только учебные данные")
    if order["invoice"]["filename"] != "invoice-demo.pdf":
        raise ValueError("Проверьте имя учебного PDF")

    processed = [i["id"] for i in order["items"] if i["status"] == "matched"]
    stages = {}
    for key, n in (("received", 0), ("matching", 7), ("offer", len(processed))):
        selected = set(processed[:n])
        items = []
        for original in order["items"]:
            item = original.copy()
            if item["id"] not in selected:
                item.update(dict.fromkeys(OFFER_FIELDS))
                item["status"] = "pending"
            items.append(item)

        amounts = [i["lineTotalKopecks"] for i in items if i["status"] == "matched"]
        stages[key] = {
            "items": items,
            "matched": len(amounts),
            "totalKopecks": sum(amounts) if amounts else None,
            "invoice": None,
        }

    # Публикация счёта не зависит от того, подобраны ли все позиции.
    invoice = order["invoice"]
    stages["offer"]["invoice"] = {
        "number": invoice["number"],
        "url": "./materials/" + invoice["filename"],
        "paymentStatus": order["paymentStatus"],
    }
    return {"number": order["number"], "payer": order["payer"], "stages": stages}

