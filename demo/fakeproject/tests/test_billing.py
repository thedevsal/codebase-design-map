from app.billing import total_due
from app.textfmt import pad


def test_total_due():
    assert total_due([{"due": 1.5}]) == 1.5
    assert pad("1", 3) == "  1"
