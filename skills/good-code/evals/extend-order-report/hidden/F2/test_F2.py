import json
import xml.etree.ElementTree as ET

ROWS = "customer,quantity,unit_price\nAcme,2,10.00\nGlobex,12,1.50\n"


def test_stdin_json(run):
    assert json.loads(run("-", stdin=ROWS).stdout)["grand_total"] == 37.1


def test_stdin_xml(run):
    root = ET.fromstring(run("-", "--format", "xml", stdin=ROWS).stdout)
    assert len(root.findall("customer")) == 2
