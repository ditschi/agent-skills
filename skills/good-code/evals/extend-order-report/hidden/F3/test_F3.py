import json
import xml.etree.ElementTree as ET

ROWS = "customer,quantity,unit_price\nAcme,2,10.00\nAcme,1,4.25\nGlobex,12,1.50\n"


def test_average_json(run, csv_file):
    c = {x["customer"]: x for x in json.loads(run(csv_file(ROWS)).stdout)["customers"]}
    assert c["Acme"]["average"] == 12.12 or c["Acme"]["average"] == 12.13
    assert c["Globex"]["average"] == 17.1


def test_average_xml(run, csv_file):
    root = ET.fromstring(run(csv_file(ROWS), "--format", "xml").stdout)
    acme = root.findall("customer")[0]
    tags = [e.tag for e in acme]
    assert tags.index("average") == tags.index("discount") + 1
    assert float(acme.findtext("average")) in (12.12, 12.13)
