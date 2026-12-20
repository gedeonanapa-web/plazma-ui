"""Сборка статической версии в docs/. Сторонних зависимостей нет."""

import json
from pathlib import Path
from shutil import copyfile

from order import load_order, prepare


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
WEB = ROOT / "web"
OUTPUT = ROOT / "docs"


def build(destination: Path = OUTPUT) -> None:
    model = prepare(load_order(DATA))
    invoice = DATA / "invoice-demo.pdf"
    if not invoice.read_bytes().startswith(b"%PDF-"):
        raise ValueError("Не удалось прочитать учебный счёт")
    page = (WEB / "index.html").read_text(encoding="utf-8")
    if page.count("<!--ORDER_DATA-->") != 1:
        raise ValueError("В шаблоне должно быть одно место для данных заявки")

    # Встроенный SVG-спрайт работает и с file:// без внешних запросов.
    page = page.replace("<!--PARTS-->", (WEB / "assets/parts.svg").read_text(encoding="utf-8"))
    # Данные внутри HTML также доступны при запуске двойным щелчком.
    encoded = json.dumps(model, ensure_ascii=False, separators=(",", ":"))
    page = page.replace("<!--ORDER_DATA-->", encoded.replace("<", r"\u003c"))
    (destination / "materials").mkdir(parents=True, exist_ok=True)
    (destination / "assets").mkdir(exist_ok=True)
    for name in ["app.js", "styles.css", "assets/mark.svg", "assets/box.svg"]:
        path = WEB / name
        copyfile(path, destination / path.relative_to(WEB))
    copyfile(invoice, destination / "materials" / invoice.name)
    (destination / "index.html").write_bytes(page.encode("utf-8"))
    (destination / ".nojekyll").write_bytes(b"")


if __name__ == "__main__":
    build()
    print("Built docs/index.html")

