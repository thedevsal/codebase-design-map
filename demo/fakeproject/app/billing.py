from app.money import cents


def open_invoices():
    return [{"id": 1, "due": cents(1250)}]


def total_due(invoices):
    return sum(i["due"] for i in invoices)
