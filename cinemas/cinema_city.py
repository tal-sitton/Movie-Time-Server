import logging
from enum import Enum

import requests

from models import Districts, LanguageType, MovieType
from models import Screening
from proxy import ProxifiedSession


class Locations(Enum):
    """
    locations and codes
    """
    GLILOT = {
        "code": "1",
        "TheatreId": "1170",
        "name": "גלילות",
        "dis": Districts.DAN,
        "coords": (32.1464, 34.8040),
    }
    RISHON = {
        "code": "2",
        "TheatreId": "1173",
        "name": "ראשון לציון",
        "dis": Districts.DAN,
        "coords": (31.9833, 34.7711),
    }
    JERUSALEM = {
        "code": "3",
        "TheatreId": "1174",
        "name": "ירושלים",
        "dis": Districts.JERUSALEM,
        "coords": (31.7830, 35.2036),
    }
    KFAR_SABBA = {
        "code": "4",
        "TheatreId": "1175",
        "name": "כפר סבא",
        "dis": Districts.SHARON,
        "coords": (32.1728, 34.9297),
    }
    NATANIA = {
        "code": "5",
        "TheatreId": "1176",
        "name": "נתניה",
        "dis": Districts.SHARON,
        "coords": (32.2911, 34.8618),
    }
    BEER_SHEVA = {
        "code": "17",
        "TheatreId": "1178",
        "name": "באר שבע",
        "dis": Districts.DAROM,
        "coords": (31.2341, 34.7994),
    }
    HADERA = {
        "code": "13",
        "TheatreId": "1350",
        "name": "חדרה",
        "dis": Districts.ZAFON,
        "coords": (31.2341, 34.7994),
    }
    ASHDOD = {
        "code": "25",
        "TheatreId": "1181",
        "name": "אשדוד",
        "dis": Districts.DAROM,
        "coords": (31.7764, 34.6641),
    }


# Cinema City moved its website to Wix (the old /tickets/* API is gone), but the ticketing
# site still exposes the same presentations API that Lev uses, keyed by TheatreId.
PRESENTATIONS_URL = "https://tickets.cinema-city.co.il/api/presentations?locationId={}&includeSynopsis=0"
ORDER_URL = "https://tickets.cinema-city.co.il/order/{}"

# Live stage shows (plays, stand-up) are sold through the same system; animated movies are tagged
# KIDSHOW, so only these exact category tokens mark a non-movie.
SHOW_CATEGORIES = {"SHOW", "מופע/הצגה"}

logger = logging.getLogger(__name__)


def find_type(presentation: dict) -> MovieType:
    if "VIP" in (presentation.get("venueName") or "").upper():
        return MovieType.m_VIP
    return MovieType.unknown


def find_dubbed(presentation: dict) -> LanguageType:
    if presentation.get("dubbedLanguage") == 2:
        return LanguageType.DUBBED
    if presentation.get("subbedLanguage") == 2:
        return LanguageType.SUBBED
    return LanguageType.UNKNOWN


def is_show(presentation: dict) -> bool:
    categories = (presentation.get("featureCategoryName") or "").split(",")
    return any(category.strip() in SHOW_CATEGORIES for category in categories)


def get_by_location(location: Locations, date: str, format_date: str, s: requests.Session) -> list[Screening]:
    logger.info(f"STARTED CINEMA CITY {location.name}")
    screenings: list[Screening] = []

    res = s.get(PRESENTATIONS_URL.format(location.value["TheatreId"]))
    for presentation in res.json()["presentations"]:
        if not presentation["dateTime"].startswith(date) or is_show(presentation):
            continue
        time = presentation["dateTime"].split(" ")[1]
        screenings.append(
            Screening(format_date, "סינמה סיטי", location.value["name"], location.value["dis"],
                      presentation["featureName"], presentation.get("featureAdditionalName"),
                      find_type(presentation), time, ORDER_URL.format(presentation["id"]),
                      location.value["coords"], find_dubbed(presentation))
        )

    logger.info(f"DONE CINEMA CITY {location.name}")
    return screenings


def get_screenings(year: str, month: str, day: str, s: requests.Session) -> list[Screening]:
    logger.info("STARTED CINEMA CITY")
    screenings: list[Screening] = []
    date = "{}-{}-{}".format(year, month.zfill(2), day.zfill(2))
    format_date = "{}-{}-{}".format(day.zfill(2), month.zfill(2), year)

    with ProxifiedSession(s) as ps:
        for location in Locations:
            try:
                screenings.extend(get_by_location(location, date, format_date, ps))
            except Exception as e:
                logger.exception(f"CINEMA CITY {location.name} failed", exc_info=e)
    logger.info("DONE CINEMA CITY")
    return screenings
