fetch("/api/invoices")
  .then((r) => r.json())
  .then((rows) => {
    document.getElementById("list").textContent = rows.length + " open";
  });
