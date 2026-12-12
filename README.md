# Nyíregyháza helyi közlekedés: mit hozhatna ki ugyanennyi busz?

Nyilvános adatokon alapuló elemzés a nyíregyházi helyi buszhálózatról: hol jó és hol gyenge ma a szolgáltatás,
és milyen menetrendi és hálózati változtatásokkal lehetne jobb **ugyanannyi buszból, kilométerből és sofőrórából**.

Készíti: Csontos Dávid, [Optifind](https://optifindlabs.com).

Állapot: előkészítés. Eredmények még nincsenek.

## Felépítés

```
data/raw/        letöltött nyers adatok (nincs verziókezelve, lásd data/raw/README.md)
data/interim/    köztes fájlok (nincs verziókezelve)
data/processed/  kis, végleges táblák
src/nyiregy/     újrahasznosítható kód
scripts/         futtatható lépések (pl. download_data.py)
notebooks/       feltáró elemzés
outputs/         térképek és ábrák
docs/            források, módszertan
```

## Adatok

Részletek: [docs/sources.md](docs/sources.md). A menetrend a KTI nyilvános, CC0 licencű GTFS-állománya.

Térképi alap: © OpenStreetMap közreműködők (ODbL). Népességi adatok: KSH.
