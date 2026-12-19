"""Campus places and directions.

Students ask for places by nickname ("Where is Conti?"), which official pages rarely use. This module
recognises place names and aliases from data/places.json, answers location questions with a short
description and a Google Maps directions link, and adds the official name to other questions that
mention a nickname (for example "fees for Conti" is searched as "fees for Conti Unity Hall").
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote_plus

from .config import BACKEND_DIR

PLACES_FILE = BACKEND_DIR / "data" / "places.json"

_LOCATION_CUE = re.compile(
    r"\b(where|wia|direction|directions|locate|located|location|find|get to|go to|reach|way to|route to|"
    r"how far|close to|near|map)\b", re.I)


@dataclass
class Place:
    name: str
    aliases: list[str]
    kind: str
    description: str
    maps_query: str
    source: dict | None = None
    patterns: list[re.Pattern] = field(default_factory=list, repr=False)

    @property
    def directions_url(self) -> str:
        return f"https://www.google.com/maps/dir/?api=1&destination={quote_plus(self.maps_query)}"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", text.lower().replace("’", "'"))).strip()


class Gazetteer:
    def __init__(self, path: Path = PLACES_FILE):
        self.places: list[Place] = []
        if path.exists():
            for p in json.loads(path.read_text(encoding="utf-8"))["places"]:
                place = Place(p["name"], [a.lower() for a in p["aliases"]], p["kind"], p["description"],
                              p["maps_query"], p.get("source"))
                # Longest aliases first, so "university hall" wins over "hall"-like shorter matches
                place.patterns = [re.compile(rf"(?<![a-z0-9]){re.escape(_norm(a))}(?![a-z0-9])")
                                  for a in sorted(place.aliases, key=len, reverse=True)]
                self.places.append(place)

    def find(self, text: str) -> tuple[Place, str] | None:
        """The place mentioned in `text` with the longest matching alias, and that alias."""
        t = _norm(text)
        best: tuple[Place, str] | None = None
        for place in self.places:
            for pat in place.patterns:
                m = pat.search(t)
                if m and (best is None or len(m.group(0)) > len(best[1])):
                    best = (place, m.group(0))
                    break
        return best

    def location_query(self, text: str) -> Place | None:
        """A place, if `text` asks where it is (or is just the place name, e.g. "conti?")."""
        hit = self.find(text)
        if not hit:
            return None
        place, alias = hit
        t = _norm(text)
        just_the_name = len(t.split()) <= len(alias.split()) + 2 and place.kind != "campus"
        if _LOCATION_CUE.search(t) or just_the_name:
            # Avoid "where do I pay fees at KNUST?" being treated as directions to the campus
            if place.kind == "campus" and not re.search(r"\b(where is|location of|directions? to|get to|go to)\b", t):
                return None
            return place
        return None

    def expand(self, text: str) -> str:
        """Add the official name when a nickname is used, to help retrieval."""
        hit = self.find(text)
        if not hit:
            return text
        place, alias = hit
        return text if place.name.lower() in text.lower() else f"{text} ({place.name})"

    @staticmethod
    def answer(place: Place) -> str:
        return (f"{place.description}\n\nTap **Directions in Google Maps** below to get directions from where "
                f"you are. If you are on campus, porters, security staff and the hall offices can also point "
                f"you the right way.")

    @staticmethod
    def sources(place: Place) -> list[dict]:
        out = [{"title": "Directions in Google Maps", "url": place.directions_url, "section": place.name}]
        if place.source:
            out.append({"title": place.source["title"], "url": place.source["url"], "section": None})
        return out
