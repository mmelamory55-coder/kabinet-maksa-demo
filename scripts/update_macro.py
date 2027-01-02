#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Макро-компас: робот обновления данных со Smart-Lab.
Запускается GitHub Actions каждые 6 часов (или вручную).
Ходит на https://new.smart-lab.ru/macro/russia СЕРВЕРОМ (CORS не существует),
парсит 65 индикаторов, обновляет macro-data.json и встроенный снимок
в macro-compass.html. Только стандартная библиотека Python.
Если Smart-Lab недоступен — старые данные НЕ портятся.
"""
import json
import re
import sys
import datetime
import urllib.request

SOURCE = "https://new.smart-lab.ru/macro/russia"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# name -> (id, group, good_when_up)  group: 1 цены, 2 выпуск, 3 рынки, 4 бюджет
MAP = {
    "Ключевая ставка Банка России": ("key_rate", 1, False),
    "Инфляция г/г": ("infl_yoy", 1, False),
    "Инфляция м/м": ("infl_mom", 1, False),
    "Инфляция с начала года": ("infl_ytd", 1, False),
    "Цель по инфляции": ("infl_target", 1, None),
    "Инфляция за неделю": ("infl_week", 1, False),
    "Инфляция с начала месяца": ("infl_mtd", 1, False),
    "Инфляция с начала года, недельная": ("infl_ytd_week", 1, False),
    "Инфляция г/г, недельная": ("infl_yoy_week", 1, False),
    "Розничные продажи г/г": ("retail_yoy", 2, True),
    "Розничные продажи м/м": ("retail_mom", 2, True),
    "Розничные продажи с начала года": ("retail_ytd", 2, True),
    "Продовольственные продажи г/г": ("food_yoy", 2, True),
    "Непродовольственные продажи г/г": ("nonfood_yoy", 2, True),
    "Оборот розничных продаж": ("retail_turnover", 2, True),
    "Промпроизводство г/г": ("ind_yoy", 2, True),
    "Промпроизводство м/м": ("ind_mom", 2, True),
    "Промпроизводство с начала года": ("ind_ytd", 2, True),
    "Промпроизводство, добыча г/г": ("ind_mining", 2, True),
    "Промпроизводство, обработка г/г": ("ind_manuf", 2, True),
    "Промпроизводство, энергетика г/г": ("ind_energy", 2, True),
    "Промпроизводство, водоснабжение г/г": ("ind_water", 2, True),
    "Промпроизводство м/м SA": ("ind_mom_sa", 2, True),
    "Промпроизводство SA, индекс": ("ind_sa_index", 2, True),
    "Бизнес-климат, экономика": ("climate_econ", 2, True),
    "Бизнес-климат, обработка": ("climate_manuf", 2, True),
    "Бизнес-климат, услуги": ("climate_services", 2, True),
    "Бизнес-климат, розница": ("climate_retail", 2, True),
    "Рост ВВП, квартал": ("gdp_q", 2, True),
    "Рост ВВП, год": ("gdp_y", 2, True),
    "ВВП в рублях, квартал": ("gdp_rub_q", 2, True),
    "ВВП в рублях, год": ("gdp_rub_y", 2, True),
    "ВВП за 4 квартала": ("gdp_4q", 2, True),
    "ВВП, сезонно сглаж.": ("gdp_sa", 2, True),
    "Рост ВВП, кв/кв": ("gdp_qoq", 2, True),
    "Дефлятор ВВП, квартал": ("deflator_q", 1, False),
    "Дефлятор ВВП, год": ("deflator_y", 1, False),
    "Покупки акций, физлица": ("stocks_phys", 3, True),
    "Покупки акций, нерезиденты": ("stocks_nonres", 3, True),
    "Покупки акций, СЗКО": ("stocks_szko", 3, True),
    "Покупки акций, прочие банки": ("stocks_banks", 3, True),
    "Покупки акций, НФО": ("stocks_nfo", 3, True),
    "Покупки акций, ДУ": ("stocks_du", 3, True),
    "Покупки акций, нефин. организации": ("stocks_nonfin", 3, True),
    "Вложения в БПИФ денежного рынка": ("mm_funds", 3, None),
    "Покупки ОФЗ, физлица": ("ofz_phys", 3, None),
    "Покупки корп. облигаций, физлица": ("corp_phys", 3, None),
    "Вложения в ОПИФ и фонды": ("opif_funds", 3, True),
    "Рублёвые депозиты": ("deposits", 3, None),
    "Курс доллара": ("usd", 3, False),
    "Госдолг, трлн ₽": ("debt_trln", 4, False),
    "Госдолг, % ВВП": ("debt_gdp", 4, False),
    "Госдолг, % ВВП (квартал)": ("debt_gdp_q", 4, False),
    "Внутренний госдолг": ("debt_internal", 4, False),
    "Внешний госдолг": ("debt_external", 4, False),
    "Доходы бюджета, накопл.": ("budget_income", 4, True),
    "Нефтегазовые доходы бюджета, накопл.": ("budget_oil", 4, True),
    "Ненефтегазовые доходы бюджета, накопл.": ("budget_nonoil", 4, True),
    "Расходы бюджета, накопл.": ("budget_expense", 4, None),
    "Баланс бюджета, накопл.": ("budget_balance", 4, True),
    "Ненефтегазовый дефицит бюджета": ("budget_nonoil_deficit", 4, True),
    "Доходы бюджета за месяц": ("budget_income_m", 4, True),
    "Расходы бюджета за месяц": ("budget_expense_m", 4, None),
    "Баланс бюджета за месяц": ("budget_balance_m", 4, True),
    "Баланс бюджета, % ВВП": ("budget_balance_gdp", 4, True),
}


def fetch(url, attempts=3):
    last = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "ru-RU,ru;q=0.9",
            })
            r = urllib.request.urlopen(req, timeout=45)
            data = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                import gzip
                data = gzip.decompress(data)
            return data.decode("utf-8", "replace")
        except Exception as e:  # noqa
            last = e
    raise RuntimeError("Smart-Lab недоступен: %s" % last)


def num(text):
    """'5 838,3 млрд ₽' -> 5838.3 ; '−4,0 %' -> -4.0"""
    if not text:
        return None
    t = text.replace("\u2212", "-").replace("\u00a0", " ").replace("\u202f", " ").replace("\u2009", " ")
    m = re.search(r"-?\d[\d ]*(?:[.,]\d+)?", t)
    if not m:
        return None
    s = m.group(0).replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def unit(text):
    t = text.replace("\u00a0", " ").replace("\u202f", " ").strip()
    m = re.search(r"-?\d[\d .,]*\s*(.*)$", t)
    return m.group(1).strip() if m else ""


def spark_points(d):
    """SVG path (M/L/H/V) -> [[x, v], ...], v: 0..100 (выше = больше)."""
    if not d:
        return []
    x = y = 0.0
    pts = []
    for cmd, args in re.findall(r"([MLHVmlhv])([^MLHVmlhv]*)", d):
        nums = [float(v) for v in re.findall(r"-?\d*\.?\d+", args.replace(",", " "))]
        rel = cmd.islower()
        c = cmd.upper()
        if c in ("M", "L"):
            for i in range(0, len(nums) - 1, 2):
                nx, ny = nums[i], nums[i + 1]
                x, y = (x + nx, y + ny) if rel else (nx, ny)
                pts.append((x, y))
        elif c == "H":
            for nx in nums:
                x = x + nx if rel else nx
                pts.append((x, y))
        elif c == "V":
            for ny in nums:
                y = y + ny if rel else ny
                pts.append((x, y))
    if not pts:
        return []
    xmax = max(p[0] for p in pts) or 1.0
    out = []
    for px, py in pts:
        v = max(0.0, min(100.0, (45.0 - py) / 45.0 * 100.0))
        out.append([round(px / xmax * 100.0, 1), round(v, 1)])
    return out


def parse(html):
    rows = re.findall(r'<tr class="data-table-visual__row[^"]*">(.*?)</tr>', html, re.S)
    items = []
    for row in rows:
        row = re.sub(r"<!--.*?-->", "", row, flags=re.S)
        m = re.search(r'data-table-visual__line--truncated" title="([^"]+)"', row)
        if not m:
            continue
        name = m.group(1).strip()
        mv = re.search(r'span--size-large[^>]*>([^<]+)<', row)
        value = mv.group(1).strip() if mv else ""
        mb = re.search(r'badge--soft[^>]*>([^<]+)<', row)
        change = mb.group(1).strip() if mb else ""
        md = re.search(r'span--secondary[^>]*>([^<]+)<', row)
        change_date = md.group(1).strip() if md else ""
        mp = re.search(r'data-table-visual__line">([^<]+)<', row)
        period = mp.group(1).strip() if mp else ""
        ms = re.search(r'data-table-visual-chart__line" d="([^"]+)"', row)
        spark = spark_points(ms.group(1)) if ms else []
        mid, group, good = MAP.get(name, (re.sub(r"\W+", "_", name).lower(), 0, None))
        ch_num = num(change)
        direction = "flat"
        if ch_num is not None and ch_num > 0:
            direction = "up"
        elif ch_num is not None and ch_num < 0:
            direction = "down"
        items.append({
            "id": mid, "name": name, "group": group,
            "value": value, "num": num(value), "unit": unit(value),
            "change": change, "change_num": ch_num, "change_date": change_date,
            "period": period, "dir": direction, "good_up": good,
            "spark": spark,
        })
    return items


def main():
    html = fetch(SOURCE)
    items = parse(html)
    # защита от мусора: если разметка сломалась — не трогаем старые данные
    key = {i["id"]: i for i in items}
    if len(items) < 50 or "key_rate" not in key or key["key_rate"]["num"] is None:
        print("WARN: разобрали только %d индикаторов — данные НЕ обновлены" % len(items))
        return 0
    payload = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": SOURCE,
        "count": len(items),
        "indicators": items,
    }
    js = json.dumps(payload, ensure_ascii=False, indent=1)
    with open("macro-data.json", "w", encoding="utf-8") as f:
        f.write(js + "\n")
    # встроенный снимок в HTML (чтобы страница работала даже офлайн/в превью)
    try:
        page = open("macro-compass.html", encoding="utf-8").read()
        pat = re.compile(r"(/\*SNAPSHOT-START\*/).*?(/\*SNAPSHOT-END\*/)", re.S)
        compact = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        new = pat.sub(lambda m: m.group(1) + "\nwindow.__MACRO_SNAPSHOT__=" + compact + ";\n" + m.group(2), page, count=1)
        if new != page:
            with open("macro-compass.html", "w", encoding="utf-8") as f:
                f.write(new)
            print("snapshot в macro-compass.html обновлён")
    except FileNotFoundError:
        pass
    print("OK: %d индикаторов, ставка=%s, инфляция=%s, доллар=%s" % (
        len(items), key["key_rate"]["value"], key["infl_yoy"]["value"], key["usd"]["value"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
