# LinkedIn bejegyzés: összehangolt követés (vázlat)

Médiafájlok (a `scripts/make_linkedin_media.py` készíti, nincsenek verziókezelve):

- kép: `outputs/linkedin/coordination_post.png` (1080 × 1350)
- videó: `outputs/linkedin/coordination_video.mp4` (1080 × 1350, 30 mp, hang nélkül; a `video/` Remotion-projekt készíti)

A `https://puffi156.github.io/nyiregy-kozelekedes` helyére a GitHub Pages címe kerül, ha az oldal kint van
(várhatóan `https://puffi156.github.io/nyiregy-kozelekedes/`).

Minden szám a `data/processed/coordination_*_20261215.csv` táblákból jön.

---

## Bejegyzés

Ugyanannyi busz, egyenletesebb követés Nyíregyházán

Nyíregyházán sok utcán több buszvonal halad együtt. Ilyenkor az utasnak mindegy, melyik vonal jön, az elsővel megy. Ha viszont a buszok szorosan egymás után érkeznek, utána hosszú szünet marad, és többet kell várni, pedig a buszok száma ugyanannyi.

Nyilvános menetrendi adatokból (KTI GTFS, egy 2026. decemberi hétköznap) megnéztem, mi történne, ha minden vonal teljes menetrendjét legfeljebb 5 perccel előbbre vagy hátrébb tolnánk. Egyetlen járat sem jön be vagy esik ki, a menetidők nem változnak.

Az eredmény:
• A közös szakaszokon a többletvárakozás (amennyivel több, mint egyenletes követésnél lenne) 11,7%-kal csökken, napközben 20,6%-kal.
• Egy példa: a Bujtos utca és a Megyei Bíróság között napközben 9,8 helyett 7,8 perc az átlagos várakozás.
• A napi 14 688 jármű-km nem változik, a becsült csúcsidei buszszám 90 helyett 89.

Átlagosan ez kis változás, 8,2 helyett 8,0 perc. Olcsó első lépés, de a nagyobb lehetőség a közös ütemben van: ha az egy utcán járó vonalak azonos alapütemre kerülnek. Ezt nézem meg következőnek.

Amit a modell nem lát: vonatcsatlakozás, iskolakezdés, gyári műszakok, sofőrbeosztás. Ezért ez nem kész javaslat, hanem kiindulópont egy beszélgetéshez. A hálózat 2026 decemberében frissült, az elemzés már az új menetrendből dolgozik, és azt keresi, mit tudnának még ugyanazok a buszok.

Interaktív térkép, módszertan és kód: https://puffi156.github.io/nyiregy-kozelekedes

#közlekedés #Nyíregyháza #nyíltadat #tömegközlekedés #adatelemzés

---

## Rövidebb változat (videó mellé)

Mi történik, ha Nyíregyháza buszvonalainak menetrendjét legfeljebb 5 perccel eltoljuk? A közös szakaszokon 11,7%-kal kevesebb a többletvárakozás, napközben 20,6%-kal, új busz és extra kilométer nélkül. Átlagosan kicsi a nyereség, de olcsó első lépés. Térkép és módszertan: https://puffi156.github.io/nyiregy-kozelekedes

## Helyettesítő szöveg (alt text)

Kép: sötét háttéren Nyíregyháza buszhálózatának térképe. A közös szakaszok zöldek, ahol a vonalak eltolásával csökken a várakozás, és pirosak, ahol nő. Alatta idővonal a Bujtos utca és a Megyei Bíróság közötti szakaszról 9 és 12 óra között: ma 9,8, eltolva 7,8 perc az átlagos várakozás. Alul három szám: 11,7% kevesebb többletvárakozás, 0 új busz, 14 688 km naponta változatlanul.

Videó: hang nélküli animáció sötét háttéren. Kirajzolódik Nyíregyháza buszhálózata, a 170 közös szakasz zölden felvillan, a kamera ráközelít a Bujtos utca és a Megyei Bíróság közötti szakaszra. Az idővonalon a buszok a helyükre csúsznak, és az átlagos várakozás 9,8 percről 7,8 percre csökken. Utána a térkép zöldre és pirosra színeződik aszerint, hol csökken és hol nő a várakozás. A végén három szám: 11,7% kevesebb többletvárakozás, 0 új busz, 14 688 km naponta változatlanul.
