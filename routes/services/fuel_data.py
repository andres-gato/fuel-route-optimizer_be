import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from routes.constants import US_STATE_CODES


@dataclass(frozen=True)
class FuelStationRecord:
    opis_id: int
    name: str
    address: str
    city: str
    state: str
    rack_id: int | None
    price: Decimal


def parse_price(value: str) -> Decimal:
    return Decimal(value.strip()).quantize(Decimal("0.0001"))


def load_fuel_records(csv_path: Path) -> list[FuelStationRecord]:
    deduped: dict[int, FuelStationRecord] = {}

    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            state = row["State"].strip().upper()
            if state not in US_STATE_CODES:
                continue

            opis_id = int(row["OPIS Truckstop ID"])
            price = parse_price(row["Retail Price"])
            city = row["City"].strip()
            rack_raw = row["Rack ID"].strip()
            rack_id = int(rack_raw) if rack_raw else None

            record = FuelStationRecord(
                opis_id=opis_id,
                name=row["Truckstop Name"].strip(),
                address=row["Address"].strip(),
                city=city,
                state=state,
                rack_id=rack_id,
                price=price,
            )

            existing = deduped.get(opis_id)
            if existing is None or record.price < existing.price:
                deduped[opis_id] = record

    return sorted(deduped.values(), key=lambda item: item.opis_id)
