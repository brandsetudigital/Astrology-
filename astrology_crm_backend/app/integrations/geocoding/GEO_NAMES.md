# Offline India place suggestions

The read-only `india-places.sqlite3` reference file is derived from the [GeoNames India country export and administrative names](https://download.geonames.org/export/dump/), retrieved December 17, 2026. It contains populated places with names, latitude, longitude, population and administrative labels. GeoNames distributes this data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Coordinates indicate the place, not the exact birth address.

To refresh the data, download `IN.zip`, `admin1CodesASCII.txt` and `admin2Codes.txt` and run `python scripts/build_india_gazetteer.py <download-directory> <new-database-path>`. Replace the read-only reference file after verifying the new build. Customer records are stored in a separate database.
