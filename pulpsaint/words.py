# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Made-up titles, band names and venues for gig-poster lettering."""
from __future__ import annotations

ADJ = ["SLUDGE", "HOLY", "FERAL", "MOLTEN", "COSMIC", "SWAMP", "GREASY", "HAUNTED", "LUCKY", "SOUR", "FUZZ",
       "NIGHT", "ROTTEN", "ELECTRIC", "MIDNIGHT", "TOXIC", "SWEET", "WILD", "SPOOKY", "LOUD", "FRIED", "STATIC",
       "GOLDEN", "BURNT", "VELVET", "RUSTY", "MUTANT", "PRAIRIE"]
NOUN = ["BINGO", "MASS", "PARADE", "REVIVAL", "JUBILEE", "PICNIC", "SERMON", "FEVER", "CIRCUS", "OPERA",
        "RODEO", "SOCIAL", "WAKE", "FAIR", "DERBY", "MATINEE", "RAFFLE", "HAYRIDE", "SEANCE", "POTLUCK",
        "STOMP", "BALL", "RITUAL", "JAMBOREE"]
SOLO = ["TOTALITY", "MOTHFEST", "GOOD BOY", "DOOMED", "OH NO", "HOT DOG", "BAD OMEN", "FULL MOON", "NIGHT SHIFT",
        "HEX", "OMEN", "LAKE EFFECT", "GREASE FIRE", "STAY WEIRD", "GLOWWORM", "BOG BODY"]
BAND_A = ["POSSUM", "LARD", "TOLLROAD", "CORNFIELD", "BASEMENT", "GRAVEL", "STEEL MILL", "TURNPIKE", "PICKLE",
          "CATFISH", "MOTH", "COUNTY LINE", "SUNDOWN", "BOG", "SILO", "DRIVE-IN"]
BAND_B = ["FUNERAL CHOIR", "COMMANDMENTS", "GHOSTFOLK", "WIZARDS", "SAINTS", "DEACONS", "WITCHES", "BRASS BAND",
          "SURF CLUB", "CRUSADERS", "PROPHETS", "ORCHESTRA", "MILITIA", "SOCIETY"]
VENUES = ["KNOTTY PINE LANES", "THE RUSTY SPUR", "VFW HALL 112", "CEDAR BOWL", "THE GRAIN ELEVATOR", "OLD MILL BARN",
          "ST. DYMPHNA BASEMENT", "LAKESHORE ROLLER RINK", "THE MOOSE LODGE", "TRI-COUNTY FAIRGROUNDS"]
TOWNS = ["KETTLE JCT", "CASS HOLLOW", "LAKE VERNE", "MILLBANK", "NORTH DUNE", "OXBOW", "BRASS CITY", "ELM FORK"]
MONTHS = ["JAN", "FEB", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUG", "SEPT", "OCT", "NOV", "DEC"]
DAYS = ["FRI", "SAT", "SUN", "THURS"]
ROMAN = ["0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV",
         "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"]
CARD_NAMES = {"moth": "THE MOTH", "skull": "DEATH-ISH", "eyeball": "THE WATCHER", "possum": "THE SAINT",
              "kraken": "THE DEEP", "hotdog": "THE FEAST", "cactus": "THE HERMIT", "mushroom": "THE SPORE",
              "cat": "THE HIGH CAT", "frog": "THE EMPEROR", "ghost": "THE VISITOR", "ufo": "THE ABDUCTION",
              "snake": "THE TEMPTER", "fish": "THE LAKE", "sunface": "THE SUN", "crow": "THE MESSENGER",
              "bomb": "THE TOWER", "eightball": "THE ORACLE", "dog": "THE GOOD BOY", "coffee": "THE MORNING", "planet": "THE WORLD",
              "bingo": "WHEEL OF LUCK"}


def title(rng) -> str:
    if rng.random() < 0.35:
        return str(rng.choice(SOLO))
    return f"{rng.choice(ADJ)} {rng.choice(NOUN)}"


def band(rng, name=None) -> str:
    """Act name for a gig poster. Blank keeps the generated name. The draws always run,
    so pinning the name never changes the other generated text."""
    generated = f"{rng.choice(BAND_A)} {rng.choice(BAND_B)}"
    if name is None or not str(name).strip():
        return generated
    return " ".join(str(name).split())


def _price(raw, generated: str) -> str:
    """User text as-is, except a bare number gets a $."""
    if raw is None or not str(raw).strip():
        return generated
    t = " ".join(str(raw).split())
    if t[0].isdigit() and t.replace(".", "", 1).isdigit():
        return "$" + t
    return t


def info(rng, date=None, venue=None, price=None, off=()):
    """Date, location and price for a gig poster.

    Blank arguments keep the generated text. The random draws always run in the
    same order, so pinning one field leaves the others as they were for that seed.
    A custom venue replaces the venue and town (the whole location). Names in `off`
    ("date", "venue", "price") are left off the line entirely.
    Returns (line, date, venue, price); a field that is off comes back as given.
    """
    d_gen = f"{rng.choice(DAYS)} {rng.choice(MONTHS)} {int(rng.integers(1, 29))}"
    v_gen = f"{rng.choice(VENUES)}  {rng.choice(TOWNS)}"
    p_gen = f"${int(rng.integers(3, 16))}"
    d = " ".join(date.split()) if date and str(date).strip() else d_gen
    v = " ".join(venue.split()) if venue and str(venue).strip() else v_gen
    pr = _price(price, p_gen)
    parts = []
    if "date" not in off:
        parts.append(d)
    if "venue" not in off:
        parts.append(v)
    if "price" not in off:
        parts.append(pr)
    return "  ".join(parts), (None if "date" in off else d), (None if "venue" in off else v), \
        (None if "price" in off else pr)
