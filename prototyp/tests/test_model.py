"""Testy poprawnosci prototypu RoomRadar.  Uruchomienie:  python -m pytest -q"""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from roomradar import Preferencje, analizuj, dzis_zbioru, przygotuj, wczytaj_oferty  # noqa: E402
from roomradar.config import KODY, wagi_roc  # noqa: E402
from roomradar.rekomendacja import p_lepszej_oferty  # noqa: E402
from roomradar.model import Zakres, filtr_ograniczen, ocen, wartosc, zakresy_odniesienia  # noqa: E402

DZIS = dzis_zbioru()


@pytest.fixture(scope="module")
def dane() -> pd.DataFrame:
    return przygotuj(wczytaj_oferty(), DZIS)


@pytest.fixture(scope="module")
def pref() -> Preferencje:
    return Preferencje(dzis=DZIS, termin_najmu=DZIS + timedelta(days=21))


def wiersz(df: pd.DataFrame, idx: str) -> pd.Series:
    return df[df["id"] == idx].iloc[0]


# ------------------------------------------------------------------ warstwa danych
def test_umowa_liczona_wg_karty(dane):
    assert wiersz(dane, "A")["umowa"] == 3   # pisemna, wypowiedzenie 1 mies., brak min. okresu
    assert wiersz(dane, "B")["umowa"] == 2   # minimalny okres 6 mies.
    assert wiersz(dane, "F")["umowa"] == 2   # wypowiedzenie 3 mies.


def test_brakujace_oplaty_sa_szacowane_i_oznaczane(dane):
    b = wiersz(dane, "B")
    mediana = dane["oplaty"].dropna().median()
    assert b["oplaty_szacowane"]
    assert b["koszt"] == pytest.approx(1400 + mediana)
    assert b["koszt_min"] <= b["koszt"] <= b["koszt_max"]
    assert any("szacowane" in u for u in b["uwagi"])
    assert not wiersz(dane, "A")["oplaty_szacowane"]


# ------------------------------------------------------------------ ograniczenia
def test_filtr_odrzuca_oferty_z_karty(dane, pref):
    f = filtr_ograniczen(dane, pref)
    assert not wiersz(f, "C")["dopuszczalna"] and "budżet" in wiersz(f, "C")["powody_odrzucenia"][0]
    assert not wiersz(f, "D")["dopuszczalna"] and "dojazd" in wiersz(f, "D")["powody_odrzucenia"][0]
    for idx in ("A", "B", "E", "F"):
        assert wiersz(f, idx)["dopuszczalna"]


def test_termin_dostepnosci(dane, pref):
    p = Preferencje(dzis=DZIS, termin_najmu=DZIS)  # pokoj potrzebny od dzis
    f = filtr_ograniczen(dane, p)
    assert not wiersz(f, "A")["dopuszczalna"]  # A dostepna dopiero za 14 dni


# ------------------------------------------------------------------ funkcje wartosci i wagi
def test_funkcja_wartosci_monotoniczna_i_obcieta():
    z_min = Zakres(najlepszy=1000, najgorszy=2000)
    assert wartosc(1000, z_min) == 1 and wartosc(2000, z_min) == 0 and wartosc(1500, z_min) == 0.5
    assert wartosc(500, z_min) == 1 and wartosc(2500, z_min) == 0
    z_max = Zakres(najlepszy=5, najgorszy=1)
    assert wartosc(5, z_max) == 1 and wartosc(3, z_max) == 0.5


def test_wagi_normalizowane_i_roc():
    p = Preferencje(wagi={k: 2.0 for k in KODY})
    assert sum(p.wagi_znormalizowane().values()) == pytest.approx(1)
    roc = wagi_roc(KODY)
    assert sum(roc.values()) == pytest.approx(1)
    assert list(roc.values()) == sorted(roc.values(), reverse=True)
    assert roc["koszt"] == pytest.approx(0.370, abs=1e-3)  # ROC dla n=7, pozycja 1
    with pytest.raises(ValueError):
        Preferencje(wagi={k: 0 for k in KODY}).wagi_znormalizowane()


def test_wynik_jest_suma_wkladow(dane, pref):
    o = ocen(filtr_ograniczen(dane, pref), pref, zakresy_odniesienia(dane, pref))
    suma = o[[f"c_{k}" for k in KODY]].sum(axis=1)
    assert np.allclose(suma, o["wynik"])
    assert o["wynik"].between(0, 1).all()


def test_dominacja_i_monotonicznosc(dane, pref):
    z = zakresy_odniesienia(dane, pref)
    a = dane[dane["id"] == "A"].copy()
    lepsza = a.copy()
    lepsza["id"], lepsza["koszt"] = "A+", a["koszt"] - 200  # taka sama, ale tansza
    o = ocen(pd.concat([a, lepsza]), pref, z)
    assert wiersz(o, "A+")["wynik"] > wiersz(o, "A")["wynik"]


def test_brak_odwracania_rang(dane, pref):
    """Stale skale: usuniecie oferty nie zmienia wynikow ani kolejnosci pozostalych."""
    z = zakresy_odniesienia(dane, pref)
    pelny = ocen(dane, pref, z).set_index("id")["wynik"]
    bez_b = ocen(dane[dane["id"] != "B"], pref, z).set_index("id")["wynik"]
    assert np.allclose(pelny.drop("B"), bez_b.loc[pelny.drop("B").index])


# ------------------------------------------------------------------ ryzyko i rekomendacja
def test_oszustwo_oznaczone_i_nie_rekomendowane(dane, pref):
    w = analizuj(dane, pref, n_mc=300)
    wysokie = w.oferty[w.oferty["ryzyko"] == "wysokie"]
    assert (wysokie["przedplata_przed_obejrzeniem"] == 1).all()
    assert w.rekomendacja.oferta_id not in set(wysokie["id"])


def test_szansa_na_lepsza_oferte():
    # rosnie z liczba przyszlych ofert, maleje z jakoscia biezacej oferty
    assert p_lepszej_oferty(0.8, 5) < p_lepszej_oferty(0.8, 20)
    assert p_lepszej_oferty(0.95, 10) < p_lepszej_oferty(0.6, 10)
    assert p_lepszej_oferty(1.0, 50) == 0          # nic lepszego nie bylo w historii
    assert p_lepszej_oferty(0.5, 0) == 0           # brak czasu -> brak szansy
    assert p_lepszej_oferty(0.0, 1, q=1.0) == 1    # kazda nowa oferta lepsza i zawsze osiagalna


def test_dluzszy_horyzont_nie_zwieksza_presji_rezerwacji(dane):
    krotki = analizuj(dane, Preferencje(dzis=DZIS, termin_najmu=DZIS + timedelta(days=5)), n_mc=100)
    dlugi = analizuj(dane, Preferencje(dzis=DZIS, termin_najmu=DZIS + timedelta(days=60)), n_mc=100)
    if krotki.rekomendacja.oferta_id == dlugi.rekomendacja.oferta_id:
        assert dlugi.rekomendacja.p_lepszej >= krotki.rekomendacja.p_lepszej


def test_brak_ofert_przy_zbyt_niskim_budzecie(dane):
    w = analizuj(dane, Preferencje(budzet=500, dzis=DZIS, termin_najmu=DZIS + timedelta(days=21)), n_mc=100)
    assert w.rekomendacja.decyzja == "BRAK OFERT"


def test_monte_carlo_powtarzalne_i_spojne(dane, pref):
    w1 = analizuj(dane, pref, n_mc=500, seed=1)
    w2 = analizuj(dane, pref, n_mc=500, seed=1)
    pd.testing.assert_frame_equal(w1.mc, w2.mc)
    assert w1.mc["p_pierwsze"].sum() == pytest.approx(1)
    assert (w1.mc["miejsce_p05"] <= w1.mc["miejsce_p95"]).all()


def test_wieksza_waga_dojazdu_promuje_krotszy_dojazd(dane):
    base = dict(dzis=DZIS, termin_najmu=DZIS + timedelta(days=21))
    tylko_dojazd = analizuj(dane, Preferencje(wagi={k: (1.0 if k == "dojazd" else 0.0) for k in KODY}, **base), 100)
    tylko_koszt = analizuj(dane, Preferencje(wagi={k: (1.0 if k == "koszt" else 0.0) for k in KODY}, **base), 100)
    wiar = lambda w: w.ranking[w.ranking["ryzyko"] != "wysokie"]  # noqa: E731
    assert wiar(tylko_dojazd).iloc[0]["dojazd"] == wiar(tylko_dojazd)["dojazd"].min()
    assert wiar(tylko_koszt).iloc[0]["koszt"] == wiar(tylko_koszt)["koszt"].min()


# ------------------------------------------------------------------ interfejs
def test_aplikacja_dziala_w_roznych_scenariuszach():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=120).run()
    assert not at.exception
    at.sidebar.radio[0].set_value("Kolejność kryteriów").run()
    assert not at.exception
    for budzet in (1200, 3000):
        at.sidebar.slider[0].set_value(budzet).run()
        assert not at.exception
