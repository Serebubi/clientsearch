"""Маппинг русских названий ниш в OSM-теги.

OSM кодирует бизнесы через `amenity=...`, `shop=...`, `craft=...`, `office=...`,
`healthcare=...`. Пользователь вводит по-русски («стоматологии», «кафе») —
этот словарь переводит ввод в один или несколько OSM-тегов для запроса Overpass.

Если ниша не найдена в словаре — fallback: text-поиск по `name` в Overpass.
"""

from __future__ import annotations

# Каждая запись: (тип тега, значение тега). Может быть несколько.
# Источник тегов: https://wiki.openstreetmap.org/wiki/Map_Features
NICHE_TO_OSM: dict[str, list[tuple[str, str]]] = {
    # --- Общепит ---
    "кафе": [("amenity", "cafe")],
    "кофейня": [("amenity", "cafe"), ("shop", "coffee")],
    "кофейни": [("amenity", "cafe"), ("shop", "coffee")],
    "ресторан": [("amenity", "restaurant")],
    "рестораны": [("amenity", "restaurant")],
    "бар": [("amenity", "bar"), ("amenity", "pub")],
    "бары": [("amenity", "bar"), ("amenity", "pub")],
    "паб": [("amenity", "pub")],
    "фастфуд": [("amenity", "fast_food")],
    "столовая": [("amenity", "fast_food")],
    "пекарня": [("shop", "bakery")],
    "пекарни": [("shop", "bakery")],
    "кондитерская": [("shop", "confectionery")],
    "мороженое": [("amenity", "ice_cream")],
    # --- Здоровье / красота ---
    "стоматология": [("amenity", "dentist"), ("healthcare", "dentist")],
    "стоматологии": [("amenity", "dentist"), ("healthcare", "dentist")],
    "зубной": [("amenity", "dentist")],
    "клиника": [("amenity", "clinic"), ("amenity", "hospital")],
    "клиники": [("amenity", "clinic"), ("amenity", "hospital")],
    "больница": [("amenity", "hospital")],
    "аптека": [("amenity", "pharmacy")],
    "аптеки": [("amenity", "pharmacy")],
    "салон красоты": [("shop", "beauty")],
    "салоны красоты": [("shop", "beauty")],
    "парикмахерская": [("shop", "hairdresser")],
    "парикмахерские": [("shop", "hairdresser")],
    "барбершоп": [("shop", "hairdresser")],
    "барбершопы": [("shop", "hairdresser")],
    "маникюр": [("shop", "nails")],
    "ногтевой сервис": [("shop", "nails")],
    "спа": [("leisure", "spa"), ("shop", "beauty")],
    "массаж": [("shop", "massage")],
    "массажный салон": [("shop", "massage")],
    "фитнес": [("leisure", "fitness_centre"), ("leisure", "sports_centre")],
    "фитнес клуб": [("leisure", "fitness_centre")],
    "спортзал": [("leisure", "fitness_centre")],
    # --- Авто ---
    "автосервис": [("shop", "car_repair")],
    "автосервисы": [("shop", "car_repair")],
    "сто": [("shop", "car_repair")],
    "шиномонтаж": [("shop", "car_repair"), ("amenity", "car_wash")],
    "автомойка": [("amenity", "car_wash")],
    "автомойки": [("amenity", "car_wash")],
    "автосалон": [("shop", "car")],
    "автосалоны": [("shop", "car")],
    "запчасти": [("shop", "car_parts")],
    "шиномонтажи": [("shop", "car_repair")],
    # --- Магазины ---
    "магазин": [("shop", "supermarket"), ("shop", "convenience")],
    "магазины": [("shop", "supermarket"), ("shop", "convenience")],
    "супермаркет": [("shop", "supermarket")],
    "продукты": [("shop", "supermarket"), ("shop", "convenience")],
    "одежда": [("shop", "clothes")],
    "обувь": [("shop", "shoes")],
    "мебель": [("shop", "furniture")],
    "цветы": [("shop", "florist")],
    "ювелирный": [("shop", "jewelry")],
    "ювелирные": [("shop", "jewelry")],
    "оптика": [("shop", "optician")],
    "зоомагазин": [("shop", "pet")],
    "зоомагазины": [("shop", "pet")],
    "электроника": [("shop", "electronics"), ("shop", "mobile_phone")],
    "книги": [("shop", "books")],
    "игрушки": [("shop", "toys")],
    # --- Услуги / мастера ---
    "ремонт техники": [("shop", "computer"), ("craft", "electronics_repair")],
    "ателье": [("craft", "tailor")],
    "химчистка": [("shop", "dry_cleaning"), ("amenity", "dry_cleaning")],
    "прачечная": [("shop", "laundry"), ("amenity", "laundry")],
    "прачечные": [("shop", "laundry"), ("amenity", "laundry")],
    "флорист": [("shop", "florist")],
    # --- Недвижимость / финансы / офис ---
    "риелтор": [("office", "estate_agent")],
    "риелторы": [("office", "estate_agent")],
    "недвижимость": [("office", "estate_agent")],
    "юрист": [("office", "lawyer")],
    "юристы": [("office", "lawyer")],
    "бухгалтер": [("office", "accountant")],
    "бухгалтеры": [("office", "accountant")],
    "страхование": [("office", "insurance")],
    "банк": [("amenity", "bank")],
    "банки": [("amenity", "bank")],
    # --- Дети / образование ---
    "детский сад": [("amenity", "kindergarten")],
    "детский клуб": [("leisure", "playground"), ("amenity", "training")],
    "курсы": [("amenity", "training")],
    "репетитор": [("office", "educational_institution")],
    "школа": [("amenity", "school")],
    # --- Прочее ---
    "ветеринария": [("amenity", "veterinary")],
    "ветклиника": [("amenity", "veterinary")],
    "ветеринарная клиника": [("amenity", "veterinary")],
    "отель": [("tourism", "hotel")],
    "отели": [("tourism", "hotel")],
    "гостиница": [("tourism", "hotel")],
    "гостиницы": [("tourism", "hotel")],
    "флористика": [("shop", "florist")],
}


def resolve_niche(query: str) -> tuple[list[tuple[str, str]], bool]:
    """Перевести пользовательский запрос в список OSM-тегов.

    Returns:
        (tags, exact) — где exact=True если нашли точное совпадение,
        False если вернулся пустой список (нужен text-search fallback).
    """
    q = query.lower().strip()
    if q in NICHE_TO_OSM:
        return NICHE_TO_OSM[q], True
    # частичное совпадение по подстроке
    for key, tags in NICHE_TO_OSM.items():
        if key in q or q in key:
            return tags, True
    return [], False
