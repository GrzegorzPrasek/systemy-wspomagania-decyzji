# RoomRadar — prototyp

Prototyp systemu wspomagania decyzji przy wyborze pokoju na wynajem dla studenta w Warszawie.

## Uruchomienie

```bash
pip install -r requirements.txt
streamlit run app.py          # aplikacja w przeglądarce (http://localhost:8501)
python -m pytest -q           # testy (16)
python analiza.py             # analizy, wykresy i liczby do raportu -> ../raport_z3/
```

## Struktura

| Plik | Warstwa | Zawartość |
|---|---|---|
| `data/oferty.csv` | dane | oferty (bieżące i historyczne) |
| `data/generuj_dane.py` | dane | generator **fikcyjnego** zbioru ofert |
| `roomradar/dane.py` | dane | wczytanie, szacowanie brakujących opłat, flagi ryzyka |
| `roomradar/config.py` | model | kryteria, wagi domyślne, wagi ROC, parametry |
| `roomradar/model.py` | model | filtr ograniczeń, funkcje wartości, ocena addytywna, wyjaśnienia |
| `roomradar/niepewnosc.py` | model | Monte Carlo, wrażliwość na wagi |
| `roomradar/rekomendacja.py` | model | ocena na tle rynku, reguła „rezerwuj teraz / czekaj” |
| `app.py` | interfejs | aplikacja Streamlit |
| `analiza.py` | — | walidacja, kalibracja, wykresy do raportu |
| `tests/test_model.py` | — | testy automatyczne |

## Dane

`data/oferty.csv` zawiera **dane fikcyjne** wygenerowane przez `data/generuj_dane.py`
(oferty A–F to przykład z karty problemu). Prawdziwe oferty wpisuje się w tym samym formacie:

| Kolumna | Opis |
|---|---|
| `id`, `dzielnica`, `zrodlo` | identyfikator, dzielnica, skąd pochodzi oferta |
| `czynsz`, `oplaty` | zł/mies.; puste `oplaty` = nie podano w ogłoszeniu (system je szacuje) |
| `m2`, `kaucja`, `stan` (1–5), `wspollokatorzy` | cechy pokoju |
| `umowa_pisemna` (0/1), `wypowiedzenie_mies`, `min_okres_mies` | warunki umowy |
| `dojazd_min`, `przesiadki` | dojazd na kampus główny PW (komunikacja miejska, poranek) |
| `umeblowany`, `jednoosobowy` (0/1), `dostepny_od` | ograniczenia |
| `data_zebrania`, `data_wycofania`, `status` | `aktualna` / `nieaktualna` |
| `obejrzana`, `przedplata_przed_obejrzeniem`, `mozliwosc_obejrzenia` (0/1) | weryfikacja i ryzyko |

Data „dzisiejsza” zbioru jest w `data/meta.txt`.
