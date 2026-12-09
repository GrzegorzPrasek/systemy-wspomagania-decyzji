# RoomRadar — elevator pitch (ok. 3 min)

Wybór pokoju na wynajem dla studenta w Warszawie
Kindracki · Kobielski · Shamrai · Prasek

---

**[0:00 – 0:35] Problem**

Wyobraźcie sobie wrzesień. Dostaliście się na Politechnikę, macie budżet 2000 zł i tydzień na znalezienie pokoju. Otwieracie Otodom, OLX, grupy na Facebooku i widzicie dziesiątki ogłoszeń. W połowie z nich nie ma opłat za media, czas dojazdu trzeba sprawdzać ręcznie, a część ofert to oszustwa. Do tego najlepszy pokój znika, zanim skończycie robić tabelkę w Excelu.

**[0:35 – 0:45] Rozwiązanie**

Dlatego wymyśliliśmy RoomRadar: system wspomagania decyzji, który pomaga studentowi wybrać pokój, zanim dobry pokój zniknie.

**[0:45 – 1:35] Jak działa: trzy kroki**

Krok pierwszy to filtr. Student podaje swoje warunki: budżet, maksymalny czas dojazdu i termin wprowadzenia. Oferty, które ich nie spełniają, od razu odpadają, zamiast zaśmiecać ranking.

Krok drugi to ranking. Student mówi, co jest dla niego ważne: cena, dojazd, metraż, standard albo warunki umowy. System układa ranking wielokryterialny i pokazuje, dlaczego dana oferta jest wysoko: co zyskała, a co straciła.

Krok trzeci to nasza przewaga, czyli decyzja. System porównuje ofertę z tym, co aktualnie dzieje się na rynku, i mówi wprost: „bierz teraz” albo „możesz poczekać”.

**[1:35 – 2:15] Architektura**

Pod spodem jest klasyczna, trzywarstwowa architektura SWD.
Warstwa danych to oferty wprowadzane jednolitym formularzem z datą zebrania, czasy dojazdu z rozkładów ZTM lub API tras oraz statystyki cen z rynku.
Warstwa modelowa to filtr ograniczeń, model wielokryterialny z wagami użytkownika, ocena oferty na tle rynku oraz flagi niepewnych danych i podejrzanych ogłoszeń.
Warstwa interfejsu to aplikacja webowa z rankingiem, porównaniem ofert i ostrzeżeniami.
To system hybrydowy, sterowany jednocześnie danymi i modelem. Prowadzi od opisu „co jest na rynku” aż do rekomendacji „co zrobić”.

**[2:15 – 2:45] Przykład**

Weźmy dwie oferty. Ochota: 1850 zł i 20 minut dojazdu. Bemowo: 1400 zł, ale bez podanych opłat i z dojazdem 45 minut. Zwykły portal pokaże tylko, że Bemowo jest tańsze. RoomRadar pokaże, że ten koszt jest niepewny, że płacicie za niego 25 minutami w każdą stronę, i ułoży kolejność według waszych priorytetów.

**[2:45 – 3:00] Zamknięcie**

RoomRadar nie decyduje za studenta i nie udaje, że zna dane, których nie ma. Wszystko, co szacunkowe, jest wyraźnie oznaczone, a po obejrzeniu pokoju ranking przelicza się od nowa.
RoomRadar to mniej scrollowania, mniej ryzyka i szybsza, lepsza decyzja, zanim dobry pokój zniknie.
