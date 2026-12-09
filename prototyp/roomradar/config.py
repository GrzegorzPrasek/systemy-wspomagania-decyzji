"""Definicje kryteriow, parametry domyslne i preferencje uzytkownika."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Kryterium:
    kod: str
    nazwa: str
    kierunek: str  # "min" albo "max"
    jednostka: str


KRYTERIA: list[Kryterium] = [
    Kryterium("koszt", "Całkowity koszt miesięczny", "min", "zł"),
    Kryterium("dojazd", "Czas dojazdu", "min", "min"),
    Kryterium("stan", "Stan i wyposażenie", "max", "1–5"),
    Kryterium("m2", "Powierzchnia", "max", "m²"),
    Kryterium("umowa", "Warunki umowy", "max", "0–3"),
    Kryterium("kaucja", "Kaucja", "min", "zł"),
    Kryterium("wspollokatorzy", "Liczba współlokatorów", "min", "os."),
]
KODY = [k.kod for k in KRYTERIA]
NAZWY = {k.kod: k.nazwa for k in KRYTERIA}

WAGI_DOMYSLNE: dict[str, float] = {
    "koszt": 0.30, "dojazd": 0.25, "stan": 0.15, "m2": 0.10,
    "umowa": 0.10, "kaucja": 0.05, "wspollokatorzy": 0.05,
}

# Parametry modelu (skalibrowane w analiza.py; opis w raporcie)
OKNO_RYNKU_DNI = 42          # z ilu dni wstecz brac oferty do porownania "na tle rynku"
PROG_TANIEJ_OFERTY = 0.70    # koszt < 70% mediany dzielnicy -> flaga "podejrzanie tanio"
WIEK_DANYCH_OSTRZEZENIE = 7  # dni od zebrania, po ktorych dane oznaczamy jako mozliwie nieaktualne


# Regula "rezerwuj teraz czy czekaj" (opis w rekomendacja.py)
SKUTECZNOSC_REZERWACJI = 0.5  # q: szansa, ze uda sie zdobyc lepsza oferte, gdy sie pojawi
PROG_REZERWUJ = 0.5          # P(lepsza) < 0.5  -> REZERWUJ TERAZ
PROG_CZEKAJ = 0.8            # P(lepsza) >= 0.8 -> MOZESZ POCZEKAC (pomiedzy: OBEJRZYJ SZYBKO)


@dataclass
class Preferencje:
    budzet: float = 2000
    max_dojazd: float = 50
    termin_najmu: date = date(2026, 12, 30)
    dzis: date = date(2026, 12, 9)
    wagi: dict[str, float] = field(default_factory=lambda: dict(WAGI_DOMYSLNE))
    wymagaj_umeblowanego: bool = True
    wymagaj_jednoosobowego: bool = True

    def wagi_znormalizowane(self) -> dict[str, float]:
        suma = sum(max(self.wagi.get(k, 0.0), 0.0) for k in KODY)
        if suma <= 0:
            raise ValueError("Suma wag musi być dodatnia")
        return {k: max(self.wagi.get(k, 0.0), 0.0) / suma for k in KODY}

    @property
    def dni_do_przeprowadzki(self) -> int:
        return (self.termin_najmu - self.dzis).days


def wagi_roc(kolejnosc: list[str]) -> dict[str, float]:
    """Wagi Rank Order Centroid z kolejnosci waznosci kryteriow (od najwazniejszego).

    w_i = (1/n) * sum_{j=i..n} 1/j. Pozwala uzytkownikowi tylko uporzadkowac kryteria.
    """
    n = len(kolejnosc)
    return {kod: sum(1 / j for j in range(i, n + 1)) / n for i, kod in enumerate(kolejnosc, start=1)}
