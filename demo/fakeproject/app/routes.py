import json

from app.billing import open_invoices


class _App:
    def __init__(self):
        self.table = {}

    def get(self, path):
        def wrap(fn):
            self.table[path] = fn
            return fn
        return wrap


app = _App()


@app.get("/api/invoices")
def invoices():
    return json.dumps(open_invoices())


@app.get("/api/invoices/<invoice_id>")
def invoice(invoice_id="0"):
    return json.dumps({"id": invoice_id})


ROUTES = app.table
