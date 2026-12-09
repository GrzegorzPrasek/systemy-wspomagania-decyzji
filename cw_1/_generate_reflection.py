import sys
from docx import Document


template, output = sys.argv[1:3]
doc = Document(template)
answers = {
    2: "Imię i nazwisko: Grzegorz Prasek",
    3: "Rola w: Odbiorca",
    6: "Największe znaczenie miało ograniczenie uciążliwości dla odbiorców. Wybraliśmy A → C: A ma podwyższone ryzyko dalszych strat, a C obejmuje szkołę. B dotyczy 600 osób, dlatego bez danych o czasie i skutkach przerwy nie można uznać, że A → C minimalizuje łączną uciążliwość.",
    10: "SWD powinien porównywać kolejność napraw według liczby odbiorców, czasu, kosztu i ryzyka oraz pokazywać, które plany mieszczą się w limitach. Nie automatyzowałbym ostatecznego wyboru: ważenie skutków społecznych i brakujących danych wymaga decyzji człowieka.",
}
for index, text in answers.items():
    doc.paragraphs[index].text = text
doc.save(output)
