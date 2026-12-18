"""Build the read-only Indian place index from the GeoNames country export."""

import argparse
import re
import sqlite3
from pathlib import Path
from zipfile import ZipFile


def build(source: Path, output: Path) -> None:
    admin = {}
    for filename in ("admin1CodesASCII.txt", "admin2Codes.txt"):
        for line in (source / filename).read_text(encoding="utf-8").splitlines():
            code, name, *_ = line.split("\t")
            if code.startswith("IN."):
                admin[code] = name

    with ZipFile(source / "IN.zip") as archive, archive.open("IN.txt") as text:
        rows = [line.decode().rstrip("\r\n").split("\t") for line in text]
    for row in rows:
        if row[7] == "ADM3":
            admin[".".join((row[8], *row[10:13]))] = row[1]

    def places():
        for row in rows:
            if row[6] != "P" or row[7] in {"PPLQ", "PPLW"}:
                continue
            code = ".".join((row[8], *row[10:13]))
            district_code = code.rsplit(".", 1)[0]
            state_code = district_code.rsplit(".", 1)[0]
            name = row[2] or row[1]
            hindi = next((value for value in row[3].split(",") if re.search(r"[\u0900-\u097f]", value)), "")
            yield (
                name, hindi, admin.get(code, ""), admin.get(district_code, ""),
                admin.get(state_code, ""), float(row[4]), float(row[5]), int(row[14] or 0),
            )

    with sqlite3.connect(output) as db:
        db.execute("CREATE TABLE place (name TEXT COLLATE NOCASE, hindi TEXT, tehsil TEXT, district TEXT, state TEXT, "
                   "latitude REAL, longitude REAL, population INTEGER)")
        db.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?)", places())
        db.execute("CREATE INDEX place_name ON place(name)")
        db.execute("CREATE INDEX place_hindi ON place(hindi) WHERE hindi <> ''")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Folder with IN.zip, admin1CodesASCII.txt and admin2Codes.txt")
    parser.add_argument("output", type=Path, help="Path to a new SQLite database")
    args = parser.parse_args()
    build(args.source, args.output)
