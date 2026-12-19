ROWS = "customer,quantity,unit_price\nAcme,2,10.00\nGlobex,12,1.50\n"


def test_csv(run, csv_file):
    out = run(csv_file(ROWS), "--format", "csv")
    assert out.returncode == 0
    assert out.stdout.strip().splitlines() == [
        "customer,orders,items,total,discount",
        "Acme,1,2,20.00,0.00",
        "Globex,1,12,17.10,0.90",
        "TOTAL,,,37.10,",
    ]
