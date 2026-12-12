Szia! A Nyíregyháza helyi közlekedését elemző projekten dolgozunk ebben a repóban. Először olvasd el a CLAUDE.md-t, a docs/sources.md-t és a data/raw/README.md-t. Ezekben benne vannak a cél, a szabályok, az adatforrások és az, amit már tudunk.

A feladat most az 1. fázis, a diagnózis. Ennek az első részét csináld meg:

1. **Környezet.** Hozd létre a Python projektet uv-vel: Python 3.12, pyproject.toml, és csak a most szükséges csomagok. Tedd importálhatóvá a src/nyiregy csomagot.

2. **Az adatok kiszűrése.** A data/raw/volanbusz_gtfs_20261212.zip-ből szűrd ki a nyíregyházi helyi hálózatot (agency_id = hkir_V-17206), és mentsd a data/interim/-be: routes, trips, stop_times, stops, calendar, calendar_dates, shapes. A zip nagy (a shapes.txt kb. 430 MB), ezért darabolva vagy streamelve olvasd. Ne bontsd ki az egészet a repóba. Készíts egy ellenőrző összesítőt, és vesd össze a CLAUDE.md-ben rögzített számokkal (69 vonalváltozat, 502 megálló, 4016 járat, egy hétköznapon 1236 járat). Ha eltérést találsz, jelezd.

3. **A hálózat leírása egy reprezentatív hétköznapra** (például 2026-12-15, szerda):
   - vonalanként: járatszám, első és utolsó indulás, követési idő csúcsban és napközben, menetidő, vonalhossz;
   - megállónként: óránkénti indulások száma és a megálló helye;
   - erőforrás-alapállapot: jármű-km, jármű-óra, és a csúcsidei járműszám becslése. A járműszámot a járatok összefűzésével becsüld (nincs block_id); a minimális fordulóidő legyen paraméter, a módszert pedig írd le a docs/methodology.md-be.

4. **Első térképek** (outputs/maps, HTML, OSM-forrásmegjelöléssel):
   - a vonalhálózat a járatsűrűség szerint színezve;
   - a megállók az óránkénti indulásszám szerint.

5. **Rövid jelentés magyarul** a végén, 10-15 sorban: mit találtál, mi tűnik gyengének vagy furcsának (például szabálytalan követési idők, párhuzamos vonalak), és mit javasolsz következő lépésnek. Ezután állj meg, és várd meg a visszajelzésemet. A lefedettségi és elérhetőségi elemzést (népesség, OSM-célpontok) még ne kezdd el.

Szabályok, röviden (a teljes lista a CLAUDE.md-ben van):
- Egyetlen számot se találj ki. Mindennek egy itteni szkriptből kell jönnie.
- Ha valamit feltételezel, írd le.
- A tónus legyen építő, a város, a szolgáltató vagy a tervezők szidása nélkül.
- Kis lépésekben commitolj helyben, de pusholni csak akkor, ha kifejezetten kérem.
- JDK-t vagy nagy rendszerszintű eszközt csak az engedélyemmel telepíts.
