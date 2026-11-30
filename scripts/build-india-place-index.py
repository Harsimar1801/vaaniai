"""Build Vaani's spelling index from the official GeoNames IN.zip country extract."""
import gzip
import sys
from pathlib import Path
from zipfile import ZipFile


def main():
    with ZipFile(sys.argv[1]) as source, source.open("IN.txt") as source_rows:
        rows = [line.decode("utf-8").rstrip("\r\n").split("\t") for line in source_rows]
    states = {row[10]:row[2] for row in rows if row[7] == "ADM1"}
    districts = {(row[10],row[11]):row[2] for row in rows if row[7] == "ADM2"}
    entries = set()
    for row in rows:
        name, aliases, feature, code = row[2], row[3], row[6], row[7]
        includes_place = feature == "P" and (aliases or int(row[14] or "0") > 0 or code == "PPLX")
        if not name or not (includes_place or code in {"ADM1","ADM2","ADM3","RSTN","AIRP","UNIV","TMPL"}):
            continue
        native = [alias for alias in aliases.split(",") if any("\u0900" <= char <= "\u097f" for char in alias)]
        entries.add("\t".join((name, districts.get((row[10],row[11]),""), states.get(row[10],""), "|".join(native))))
    output = Path(__file__).resolve().parents[1] / "backend/app/location/india-spellings.tsv.gz"
    output.write_bytes(gzip.compress(("\n".join(sorted(entries))+"\n").encode("utf-8"), mtime=0))
    print(f"{len(entries)} entries, {output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
