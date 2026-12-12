# LinkedIn bejegyzések: összehangolt követés (vázlat)

Médiafájlok (a `scripts/make_linkedin_media.py` készíti, nincsenek verziókezelve):

- kép: `outputs/linkedin/coordination_post.png` (1080 × 1350)
- videó: `outputs/linkedin/coordination_video.mp4` (1080 × 1350, 30 mp, hang nélkül; a `video/` Remotion-projekt készíti)

Az interaktív oldal: https://optifindlabs.com/demos/nyiregykozlekedes/ (magyar) és
https://optifindlabs.com/demos/nyiregyhaza-bus-network/ (angol). A régi GitHub Pages-cím ide irányít át.

Minden szám a `data/processed/coordination_*_20261215.csv` táblákból jön.

Felállás: a fő bejegyzés az Optifind oldalán jelenik meg a videóval, a saját fiók rövid szöveggel
osztja meg. Ha a személyes fiók a fő bejegyzés, az 1. szöveg „Megnéztük” helyett „Megnéztem” alakkal
működik, a 3. pedig az Optifind oldal megosztó szövege lesz.

---

## 1. Optifind oldal, magyarul (videóval)

Ugyanannyi busz, egyenletesebb követés Nyíregyházán

Nyíregyházán sok utcán több buszvonal halad együtt. Ilyenkor az utasnak mindegy, melyik vonal jön, az elsővel megy. Ha viszont a buszok szorosan egymás után érkeznek, utána hosszú szünet marad, és többet kell várni, pedig a buszok száma ugyanannyi.

Nyilvános menetrendi adatokból (KTI GTFS, egy 2026. decemberi hétköznap) megnéztük, mi történne, ha minden vonal teljes menetrendjét legfeljebb 5 perccel előbbre vagy hátrébb tolnánk. Egyetlen járat sem jön be vagy esik ki, a menetidők nem változnak.

Az eredmény:
• A közös szakaszokon a többletvárakozás (amennyivel több, mint egyenletes követésnél lenne) 11,7%-kal csökken, napközben 20,6%-kal.
• Egy példa: a Bujtos utca és a Megyei Bíróság között napközben 9,8 helyett 7,8 perc az átlagos várakozás.
• A napi 14 688 jármű-km nem változik, a becsült csúcsidei buszszám 90 helyett 89.

Átlagosan ez kis változás, 8,2 helyett 8,0 perc. Olcsó első lépés, a nagyobb lehetőség a közös ütemben van: ha az egy utcán járó vonalak azonos alapütemre kerülnek. Ezt nézzük meg következőnek.

Amit a modell nem lát: vonatcsatlakozás, iskolakezdés, gyári műszakok, sofőrbeosztás. Ezért ez nem kész javaslat, hanem kiindulópont egy beszélgetéshez. A hálózat 2026 decemberében frissült, az elemzés már az új menetrendből dolgozik, és azt keresi, mit tudnának még ugyanazok a buszok.

Interaktív térkép, módszertan és kód: https://optifindlabs.com/demos/nyiregykozlekedes/

#közlekedés #Nyíregyháza #nyíltadat #tömegközlekedés #optimalizálás

---

## 2. Optifind oldal, angolul (ha külön angol bejegyzés is lesz)

Same buses, more even intervals in Nyíregyháza

On many streets in Nyíregyháza, Hungary, several bus lines share the same route. Passengers simply take the first bus that comes. When buses arrive one right after another, a long gap follows, and people wait longer even though the number of buses is the same.

Using the public timetable (KTI GTFS, a weekday in December 2026), we looked at what happens if the whole timetable of each line moves by at most 5 minutes, earlier or later. No trip is added or removed and running times stay the same.

The result:
• On shared corridors, excess waiting (the part above what perfectly even intervals would give) falls by 11.7%, and by 20.6% at midday.
• One example: between Bujtos utca and Megyei Bíróság the mean wait at midday drops from 9.8 to 7.8 minutes.
• The 14,688 vehicle-km a day stay the same; the estimated peak bus count goes from 90 to 89.

On average the change is small, 8.2 instead of 8.0 minutes. It is a cheap first step. The larger opportunity is a common rhythm, with lines that share a street running on the same base interval. That is what we look at next.

What the model does not see: train connections, school start times, factory shifts, driver rosters. So this is not a ready plan but a starting point for a conversation.

Interactive map, method and code: https://optifindlabs.com/demos/nyiregyhaza-bus-network/

#publictransport #opendata #optimisation #transitplanning

---

## 3. Saját fiók, megosztás rövid szöveggel

Az elmúlt hetekben a nyíregyházi buszhálózat nyilvános menetrendjével dolgoztam. Az első, legegyszerűbb kérdés az volt, mennyit segít, ha az egy utcán járó vonalak néhány perccel arrébb tolódnak. Új busz és plusz kilométer nélkül 11,7%-kal kevesebb a többletvárakozás a közös szakaszokon. A térképen meg lehet nézni, hol javul és hol romlik.

Ha a saját fiók lesz a fő bejegyzés, az Optifind oldal megosztó szövege:

Új nyilvános demó: Nyíregyháza buszhálózata, csak a nyilvános menetrendből számolva. A térkép, a módszertan és a kód is elérhető.

---

## Rövidebb változat (videó mellé)

Mi történik, ha Nyíregyháza buszvonalainak menetrendjét legfeljebb 5 perccel eltoljuk? A közös szakaszokon 11,7%-kal kevesebb a többletvárakozás, napközben 20,6%-kal, új busz és extra kilométer nélkül. Átlagosan kicsi a nyereség, de olcsó első lépés. Térkép és módszertan: https://optifindlabs.com/demos/nyiregykozlekedes/

## Helyettesítő szöveg (alt text)

Kép: sötét háttéren Nyíregyháza buszhálózatának térképe. A közös szakaszok zöldek, ahol a vonalak eltolásával csökken a várakozás, és pirosak, ahol nő. Alatta idővonal a Bujtos utca és a Megyei Bíróság közötti szakaszról 9 és 12 óra között: ma 9,8, eltolva 7,8 perc az átlagos várakozás. Alul három szám: 11,7% kevesebb többletvárakozás, 0 új busz, 14 688 km naponta változatlanul.

Videó: hang nélküli animáció sötét háttéren. Kirajzolódik Nyíregyháza buszhálózata, a 170 közös szakasz zölden felvillan, a kamera ráközelít a Bujtos utca és a Megyei Bíróság közötti szakaszra. Az idővonalon a buszok a helyükre csúsznak, és az átlagos várakozás 9,8 percről 7,8 percre csökken. Utána a térkép zöldre és pirosra színeződik aszerint, hol csökken és hol nő a várakozás. A végén három szám: 11,7% kevesebb többletvárakozás, 0 új busz, 14 688 km naponta változatlanul.
