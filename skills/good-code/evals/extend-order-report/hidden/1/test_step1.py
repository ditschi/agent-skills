import json
import xml.etree.ElementTree as ET

BASE = "customer,quantity,unit_price\nAcme,2,10.00\nGlobex,12,1.50\nAcme,1,4.25\n ,3,1.00\nInitech,10,2.00\n"


def test_json_default_unchanged(run, csv_file):
    out = run(csv_file(BASE))
    assert out.returncode == 0
    data = json.loads(out.stdout)
    assert [c["customer"] for c in data["customers"]] == ["Acme", "Globex", "Initech"]
    acme = data["customers"][0]
    assert (acme["customer"], acme["orders"], acme["items"], acme["total"]) == ("Acme", 2, 3, 24.25)
    assert data["grand_total"] == 60.35


def test_json_explicit(run, csv_file):
    assert json.loads(run(csv_file(BASE), "--format", "json").stdout)["grand_total"] == 60.35


def test_xml(run, csv_file):
    out = run(csv_file(BASE), "--format", "xml")
    assert out.returncode == 0
    root = ET.fromstring(out.stdout)
    assert root.tag == "report"
    custs = root.findall("customer")
    assert [c.findtext("name") for c in custs] == ["Acme", "Globex", "Initech"]
    assert int(custs[1].findtext("orders")) == 1
    assert int(custs[1].findtext("items")) == 12
    assert float(custs[1].findtext("total")) == 17.1
    assert float(root.findtext("grand_total")) == 60.35


def test_usage_without_args(run):
    assert run().returncode == 2
