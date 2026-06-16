from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.test import TestCase

from routes.services.fuel_data import load_fuel_records


class FuelDataTests(TestCase):
    def test_load_fuel_records_deduplicates_and_filters_us_only(self):
        csv_content = (
            "OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price\n"
            "1,Station A,US-1,Alpha,TX,100,3.50\n"
            "1,Station A,US-1,Alpha,TX,100,3.10\n"
            "2,Station B,US-2,Beta,ON,200,2.50\n"
            "3,Station C,US-3,Gamma,CA,300,4.25\n"
        )

        with NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as handle:
            handle.write(csv_content)
            csv_path = Path(handle.name)

        try:
            records = load_fuel_records(csv_path)
        finally:
            csv_path.unlink()

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].opis_id, 1)
        self.assertEqual(records[0].price, Decimal("3.1000"))
        self.assertEqual(records[1].opis_id, 3)
        self.assertEqual(records[1].state, "CA")
