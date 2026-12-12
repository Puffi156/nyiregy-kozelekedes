# Nyíregyháza helyi közlekedés: mit hozhatna ki ugyanennyi busz?

Nyilvános adatokon alapuló elemzés a nyíregyházi helyi buszhálózatról: hol jó és hol gyenge ma a szolgáltatás,
és milyen menetrendi és hálózati változtatásokkal lehetne jobb **ugyanannyi buszból, kilométerből és sofőrórából**.

Készíti: Csontos Dávid, [Optifind](https://optifindlabs.com).

Állapot: 1. fázis (diagnózis) első része és a 2. fázis első lépése (összehangolt követés) kész.

**Interaktív oldal:** élesben az Optifind oldalán fut: https://optifindlabs.com/demos/nyiregykozlekedes/
A teljes, önálló változat a `site/` mappában van (térkép OpenStreetMap-háttérrel, idővonal, eredmények);
helyben: `uv run python -m http.server 8765 --directory site`. Az optifindlabs.com-os oldal ugyanezt az
`app.js`-t és `data.js`-t használja, csempék nélkül (`data-tiles="off"`), ezért elemzésfrissítés után a két
fájlt oda is át kell másolni. A régi GitHub Pages-cím (`pages-redirect/`) átirányít az új címre.

## Futtatás

```
uv sync
uv run python scripts/filter_gtfs.py          # Nyíregyháza kiszűrése az országos GTFS-ből
uv run python scripts/validate_subset.py      # darabszámok ellenőrzése
uv run python scripts/describe_network.py     # 1. fázis: vonalak, megállók, erőforrás
uv run python scripts/build_maps.py           # 1. fázis térképei (outputs/maps)
uv run python scripts/coordinate_headways.py  # 2. fázis: összehangolt követés (kb. 40 perc)
uv run python scripts/export_web.py           # site/data.js a weboldalhoz
uv run python scripts/make_linkedin_media.py  # LinkedIn-kép (outputs/linkedin)
uv run python scripts/export_video_data.py    # video/src/data.json a videóhoz
```

A LinkedIn-videót a `video/` mappában lévő Remotion-projekt készíti (Node.js kell hozzá;
a csomagok és a renderelő böngésző a `video/node_modules` mappába kerülnek):

```
cd video
npm install
npm run render    # outputs/linkedin/coordination_video.mp4
npm run studio    # élő előnézet a böngészőben
```

## Felépítés

```
data/raw/        letöltött nyers adatok (nincs verziókezelve, lásd data/raw/README.md)
data/interim/    köztes fájlok (nincs verziókezelve)
data/processed/  kis, végleges táblák
src/nyiregy/     újrahasznosítható kód
scripts/         futtatható lépések (pl. download_data.py)
notebooks/       feltáró elemzés
outputs/         térképek és ábrák
site/            önálló statikus weboldal (helyben futtatható)
pages-redirect/  GitHub Pages: átirányítás az optifindlabs.com-os demóra
docs/            források, módszertan
```

## Adatok

Részletek: [docs/sources.md](docs/sources.md). A menetrend a KTI nyilvános, CC0 licencű GTFS-állománya.

Térképi alap: © OpenStreetMap közreműködők (ODbL). Népességi adatok: KSH.
