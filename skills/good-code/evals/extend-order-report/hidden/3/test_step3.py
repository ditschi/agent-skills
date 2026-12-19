import json
import xml.etree.ElementTree as ET

ROWS = "customer,quantity,unit_price\nAcme,2,10.00\nGlobex,12,1.50\nInitech,50,1.00\nInitech,9,1.00\n"


def by_name(data):
    return {c["customer"]: c for c in data["customers"]}


def test_tiers_and_discount_json(run, csv_file):
    c = by_name(json.loads(run(csv_file(ROWS)).stdout))
    assert c["Acme"]["total"] == 20.0 and c["Acme"]["discount"] == 0
    assert c["Globex"]["total"] == 17.1 and c["Globex"]["discount"] == 0.9
    assert c["Initech"]["total"] == 54.0 and c["Initech"]["discount"] == 5.0


def test_discount_xml(run, csv_file):
    root = ET.fromstring(run(csv_file(ROWS), "--format", "xml").stdout)
    ini = [c for c in root.findall("customer") if c.findtext("name") == "Initech"][0]
    tags = [e.tag for e in ini]
    assert tags.index("discount") == tags.index("total") + 1
    assert float(ini.findtext("discount")) == 5.0
