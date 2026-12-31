import csv
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / "demo-data"
items = [("001", "PCS"), ("002", "BOX"), ("017", "PCS"), ("021", "SET"), ("060", "ROLL"), ("106", "PACK")]
with (folder / "items.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["sku", "uom"])
    writer.writerows(items)
with (folder / "stock-transfers.csv").open("w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["doc", "source", "destination", "sku", "uom", "qty", "date"])
    for n in range(1, 21):
        source, dest = [("JB", "KL"), ("KL", "PG"), ("PG", "JB")][n % 3]
        for k in range(3):
            sku, uom = items[(n + k) % len(items)]
            qty = str(2 + (n * 3 + k) % 24)
            doc = f"ST-{2400 + n}"
            day = f"2026-05-{n:02d}"
            if n == 2 and k == 1:
                uom = "PCS"
            if n == 4 and k == 1:
                qty = "0"
            if n == 5:
                dest = source
            if n == 6 and k == 0:
                sku = "1"
            if n == 8:
                day = "03/04/2026"
            if n == 11:
                dest = ""
            if n == 15 and k == 2:
                qty = "two"
            if n in (1, 9, 12) and k == 1:
                sku = "\u200b" + sku + " "
            if n in (3, 10, 16):
                day = f"{n + 10:02d}/05/2026"
            if n == 19:
                source = " " + source
            writer.writerow(
                ([doc, source, dest] if k == 0 else ["", "", ""]) + [sku, uom, qty, day if k == 0 else ""]
            )
