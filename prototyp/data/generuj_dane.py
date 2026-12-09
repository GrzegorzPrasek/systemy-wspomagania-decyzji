"""Generator FIKCYJNEGO zbioru ofert do prototypu RoomRadar.

Zbior zastepuje oferty zbierane recznie, dopoki zespol ich nie zbierze.
Prawdziwe oferty wpisuje sie do oferty.csv w tym samym formacie (kolumny opisane w README).

Uruchomienie:  python data/generuj_dane.py
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path

import numpy as np

DZIS = date(2026, 12, 9)  # data "dzisiejsza" zbioru, zapisana tez w pliku meta
SEED = 2026

# dzielnica: (typowy calkowity koszt [zl], typowy dojazd na kampus glowny PW [min], rozrzut dojazdu)
DZIELNICE = {
    "Śródmieście": (2150, 12, 4),
    "Ochota": (1800, 20, 5),
    "Mokotów": (1800, 24, 6),
    "Wola": (1800, 25, 5),
    "Żoliborz": (1750, 30, 5),
    "Praga-Południe": (1600, 30, 6),
    "Praga-Północ": (1550, 30, 6),
    "Ursynów": (1650, 32, 6),
    "Bielany": (1550, 38, 6),
    "Bemowo": (1500, 42, 6),
    "Targówek": (1450, 42, 7),
    "Ursus": (1400, 48, 7),
    "Białołęka": (1350, 58, 9),
    "Wawer": (1350, 55, 9),
}

# Oferty z karty problemu (Zadanie 1) - zachowane, aby przyklad byl spojny.
# koszt podany w karcie jako calosc -> rozbity na czynsz + oplaty (B: oplaty nieznane).
OFERTY_KARTA = [
    # id, dzielnica, czynsz, oplaty, m2, kaucja, stan, wsp, pisemna, wypow, min_okres, dojazd, przesiadki
    ("A", "Ochota", 1650, 200, 12, 1700, 4, 2, 1, 1, 0, 20, 0),
    ("B", "Bemowo", 1400, None, 14, 1400, 3, 3, 1, 1, 6, 45, 1),
    ("C", "Śródmieście", 2100, 200, 11, 4600, 5, 1, 1, 1, 0, 10, 0),
    ("D", "Białołęka", 1250, 150, 15, 1300, 3, 2, 1, 3, 0, 65, 2),
    ("E", "Mokotów", 1500, 200, 10, 1700, 3, 1, 1, 1, 0, 30, 1),
    ("F", "Wola", 1750, 200, 13, 2000, 5, 1, 1, 3, 0, 25, 0),
]

KOLUMNY = [
    "id", "dzielnica", "czynsz", "oplaty", "m2", "kaucja", "stan", "wspollokatorzy",
    "umowa_pisemna", "wypowiedzenie_mies", "min_okres_mies", "dojazd_min", "przesiadki",
    "umeblowany", "jednoosobowy", "dostepny_od", "data_zebrania", "data_wycofania",
    "status", "obejrzana", "przedplata_przed_obejrzeniem", "mozliwosc_obejrzenia", "zrodlo",
]


def main() -> None:
    rng = np.random.default_rng(SEED)
    wiersze: list[dict] = []
    nazwy = list(DZIELNICE)

    def losowa_oferta(idx: str, zebrana: date, aktualna: bool) -> dict:
        dz = nazwy[rng.integers(len(nazwy))]
        koszt_typ, dojazd_typ, rozrzut = DZIELNICE[dz]
        m2 = int(np.clip(rng.normal(12, 2.5), 7, 20))
        stan = int(np.clip(round(rng.normal(3.3, 1.0)), 1, 5))
        koszt = koszt_typ + 35 * (m2 - 12) + 90 * (stan - 3) + rng.normal(0, 140)
        oplaty = int(round(rng.normal(190, 45) / 10) * 10)
        czynsz = int(round((koszt - oplaty) / 50) * 50)
        oplaty_znane = rng.random() > 0.3
        dojazd = int(np.clip(rng.normal(dojazd_typ, rozrzut), 6, 80))
        przesiadki = int(rng.choice([0, 1, 2], p=[0.45, 0.4, 0.15]))
        kaucja = int(round(czynsz * rng.choice([0.8, 1.0, 1.0, 1.5, 2.0]) / 100) * 100)
        dostepny = DZIS + timedelta(days=int(rng.integers(-10, 45)))
        oszustwo = rng.random() < 0.06
        if oszustwo:  # typowy wzorzec oszustwa: bardzo tanio, przedplata, brak ogladania
            czynsz = int(czynsz * 0.6)
            stan = 5
        zycie = int(rng.integers(1, 15)) if not aktualna else None
        return {
            "id": idx,
            "dzielnica": dz,
            "czynsz": czynsz,
            "oplaty": oplaty if (oplaty_znane and not oszustwo) else "",
            "m2": m2,
            "kaucja": kaucja,
            "stan": stan,
            "wspollokatorzy": int(rng.choice([0, 1, 2, 3, 4], p=[0.05, 0.3, 0.35, 0.2, 0.1])),
            "umowa_pisemna": int(rng.random() > 0.15),
            "wypowiedzenie_mies": int(rng.choice([1, 1, 2, 3])),
            "min_okres_mies": int(rng.choice([0, 0, 6, 12])),
            "dojazd_min": dojazd,
            "przesiadki": przesiadki,
            "umeblowany": int(rng.random() > 0.08),
            "jednoosobowy": int(rng.random() > 0.07),
            "dostepny_od": dostepny.isoformat(),
            "data_zebrania": zebrana.isoformat(),
            "data_wycofania": "" if aktualna else (zebrana + timedelta(days=zycie)).isoformat(),
            "status": "aktualna" if aktualna else "nieaktualna",
            "obejrzana": 0,
            "przedplata_przed_obejrzeniem": int(oszustwo or rng.random() < 0.02),
            "mozliwosc_obejrzenia": int(not oszustwo),
            "zrodlo": str(rng.choice(["Otodom", "OLX", "grupa FB"])),
        }

    # historia rynku: oferty zebrane w ostatnich 6 tygodniach, juz wycofane
    for i in range(70):
        zebrana = DZIS - timedelta(days=int(rng.integers(8, 42)))
        wiersze.append(losowa_oferta(f"H{i + 1:02d}", zebrana, aktualna=False))
    # biezace oferty
    for i in range(24):
        zebrana = DZIS - timedelta(days=int(rng.integers(0, 8)))
        wiersze.append(losowa_oferta(f"N{i + 1:02d}", zebrana, aktualna=True))
    # oferty z karty problemu (biezace)
    for (idx, dz, czynsz, oplaty, m2, kaucja, stan, wsp, pis, wyp, mino, doj, prz) in OFERTY_KARTA:
        wiersze.append({
            "id": idx, "dzielnica": dz, "czynsz": czynsz, "oplaty": "" if oplaty is None else oplaty,
            "m2": m2, "kaucja": kaucja, "stan": stan, "wspollokatorzy": wsp, "umowa_pisemna": pis,
            "wypowiedzenie_mies": wyp, "min_okres_mies": mino, "dojazd_min": doj, "przesiadki": prz,
            "umeblowany": 1, "jednoosobowy": 1, "dostepny_od": (DZIS + timedelta(days=14)).isoformat(),
            "data_zebrania": (DZIS - timedelta(days=1)).isoformat(), "data_wycofania": "",
            "status": "aktualna", "obejrzana": 0, "przedplata_przed_obejrzeniem": 0,
            "mozliwosc_obejrzenia": 1, "zrodlo": "przyklad z karty problemu",
        })

    out = Path(__file__).with_name("oferty.csv")
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KOLUMNY)
        w.writeheader()
        w.writerows(wiersze)
    Path(__file__).with_name("meta.txt").write_text(f"dzis={DZIS.isoformat()}\n", encoding="utf-8")
    print(f"Zapisano {len(wiersze)} ofert do {out}")


if __name__ == "__main__":
    main()
