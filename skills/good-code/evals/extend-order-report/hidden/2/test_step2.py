import json
import xml.etree.ElementTree as ET

DATED = "customer,quantity,unit_price,date\nAcme,2,10.00,2026-01-05\nAcme,1,4.25,2026-03-01\nGlobex,12,1.50,\nInitech,10,2.00,2026-02-01\n"


def test_since_json(run, csv_file):
    data = json.loads(run(csv_file(DATED), "--since", "2026-02-01").stdout)
    assert [c["customer"] for c in data["customers"]] == ["Acme", "Initech"]
    assert data["customers"][0]["total"] == 4.25
    assert data["customers"][0]["orders"] == 1
    assert data["grand_total"] == 23.25


def test_since_xml(run, csv_file):
    root = ET.fromstring(run(csv_file(DATED), "--since", "2026-02-01", "--format", "xml").stdout)
    assert [c.findtext("name") for c in root.findall("customer")] == ["Acme", "Initech"]


def test_without_since_counts_all(run, csv_file):
    data = json.loads(run(csv_file(DATED)).stdout)
    assert len(data["customers"]) == 3
