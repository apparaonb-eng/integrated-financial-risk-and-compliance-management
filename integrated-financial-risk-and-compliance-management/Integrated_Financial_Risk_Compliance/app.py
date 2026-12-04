"""Integrated Financial Risk and Compliance Management (Flask + SQLite)."""
import os
import sqlite3
from contextlib import closing
from datetime import date

from flask import Flask, abort, redirect, render_template_string, request, url_for

app = Flask(__name__)
app.config["DATABASE"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "finance.db")

LARGE_AMOUNT = 1_000_000  # demo threshold, not a legal limit
STATUSES = ["Pending", "Compliant", "Non-Compliant"]


def connect():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn


def query(sql, args=()):
    with closing(connect()) as conn:
        return conn.execute(sql, args).fetchall()


def execute(sql, args=()):
    with closing(connect()) as conn, conn:
        conn.execute(sql, args)


def init_db():
    with closing(connect()) as conn, conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS risks (
            id INTEGER PRIMARY KEY, title TEXT, category TEXT,
            likelihood INTEGER, impact INTEGER, owner TEXT, status TEXT DEFAULT 'Open');
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY, customer TEXT, amount REAL, mode TEXT,
            flag TEXT, reviewed INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS compliance (
            id INTEGER PRIMARY KEY, requirement TEXT, due TEXT, status TEXT DEFAULT 'Pending');
        """)
        if not conn.execute("SELECT 1 FROM risks").fetchone():
            conn.executemany("INSERT INTO risks (title, category, likelihood, impact, owner) VALUES (?,?,?,?,?)",
                             [("Loan default", "Credit", 4, 4, "Credit Team"),
                              ("Interest rate change", "Market", 3, 3, "Treasury"),
                              ("System outage", "Operational", 2, 5, "IT Team")])
            conn.executemany("INSERT INTO compliance (requirement, due) VALUES (?,?)",
                             [("Customer KYC review", "2026-12-31"),
                              ("Internal audit report", "2026-11-30"),
                              ("Data protection check", "2027-01-15")])


def level(score):
    return "High" if score >= 15 else "Medium" if score >= 8 else "Low"


def check_transaction(amount, mode):
    """Simple rule-based screening."""
    reasons = []
    if amount >= LARGE_AMOUNT:
        reasons.append("Large amount")
    if mode == "Cash" and amount >= LARGE_AMOUNT / 5:
        reasons.append("High-value cash")
    return ", ".join(reasons)


PAGE = """
<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Financial Risk and Compliance</title>
<style>
 body{font-family:Arial,sans-serif;margin:0;background:#f4f4f8;color:#1f2937}
 nav{background:#27235c;padding:14px 20px}
 nav a{color:#fff;margin-right:18px;text-decoration:none;font-weight:bold}
 main{max-width:900px;margin:auto;padding:20px}
 .cards{display:flex;gap:12px;flex-wrap:wrap}
 .card{background:#fff;padding:16px;border-radius:8px;flex:1;min-width:150px}
 .card b{display:block;font-size:28px}
 .scroll{overflow-x:auto}
 table{width:100%;border-collapse:collapse;background:#fff;margin-top:14px}
 th,td{border:1px solid #dadae5;padding:9px;text-align:left}
 form.box{display:flex;gap:10px;flex-wrap:wrap}
 input,select,button{padding:8px}
 button{background:#4f46b8;color:#fff;border:0;border-radius:4px;cursor:pointer}
 .High,.bad{color:#b42318;font-weight:bold} .Medium{color:#a15c00;font-weight:bold} .Low{color:#13795b;font-weight:bold}
</style></head><body>
<nav><a href="/">Dashboard</a><a href="/risks">Risks</a>
<a href="/transactions">Transactions</a><a href="/compliance">Compliance</a></nav>
<main>BODY</main></body></html>
"""


def page(body, **data):
    return render_template_string(PAGE.replace("BODY", body), **data)


def text(field):
    value = request.form[field].strip()
    if not value:
        abort(400)
    return value


@app.route("/")
def dashboard():
    open_risks = query("SELECT likelihood*impact AS score FROM risks WHERE status='Open'")
    items = query("SELECT * FROM compliance")
    compliant = sum(i["status"] == "Compliant" for i in items)
    return page("""
    <h1>Integrated Financial Risk and Compliance Management</h1>
    <div class="cards">
     <div class="card">Open Risks<b>{{ risks }}</b></div>
     <div class="card">High Risks<b>{{ high }}</b></div>
     <div class="card">Alerts to Review<b>{{ alerts }}</b></div>
     <div class="card">Compliance Score<b>{{ score }}%</b></div>
    </div>
    <h2>Overdue Requirements</h2>
    {% for i in overdue %}<p class="bad">{{ i.requirement }} (due {{ i.due }})</p>
    {% else %}<p>Nothing is overdue.</p>{% endfor %}
    """, risks=len(open_risks), high=sum(level(r["score"]) == "High" for r in open_risks),
        alerts=query("SELECT COUNT(*) c FROM transactions WHERE flag!='' AND reviewed=0")[0]["c"],
        score=round(100 * compliant / len(items)) if items else 0,
        overdue=[i for i in items if i["status"] != "Compliant" and i["due"] < date.today().isoformat()])


@app.route("/risks", methods=["GET", "POST"])
def risks():
    if request.method == "POST":
        likelihood = request.form.get("likelihood", type=int)
        impact = request.form.get("impact", type=int)
        if likelihood not in range(1, 6) or impact not in range(1, 6):
            abort(400)
        execute("INSERT INTO risks (title, category, likelihood, impact, owner) VALUES (?,?,?,?,?)",
                (text("title"), text("category"), likelihood, impact, text("owner")))
        return redirect(url_for("risks"))
    return page("""
    <h1>Risk Register</h1>
    <form class="box" method="post">
     <input name="title" placeholder="Risk title" required>
     <select name="category"><option>Credit</option><option>Market</option><option>Operational</option><option>Liquidity</option></select>
     <input type="number" name="likelihood" min="1" max="5" placeholder="Likelihood 1-5" required>
     <input type="number" name="impact" min="1" max="5" placeholder="Impact 1-5" required>
     <input name="owner" placeholder="Owner" required>
     <button>Add Risk</button>
    </form>
    <div class="scroll"><table><tr><th>Risk</th><th>Category</th><th>Score</th><th>Level</th><th>Owner</th><th>Status</th></tr>
    {% for r in rows %}{% set s = r.likelihood * r.impact %}
    <tr><td>{{ r.title }}</td><td>{{ r.category }}</td><td>{{ s }}</td><td class="{{ level(s) }}">{{ level(s) }}</td><td>{{ r.owner }}</td>
    <td>{% if r.status == 'Open' %}<form method="post" action="/risks/{{ r.id }}/close"><button>Close</button></form>{% else %}Closed{% endif %}</td></tr>
    {% endfor %}</table></div>
    """, rows=query("SELECT * FROM risks ORDER BY likelihood*impact DESC"), level=level)


@app.post("/risks/<int:item>/close")
def close_risk(item):
    execute("UPDATE risks SET status='Closed' WHERE id=?", (item,))
    return redirect(url_for("risks"))


@app.route("/transactions", methods=["GET", "POST"])
def transactions():
    if request.method == "POST":
        amount = request.form.get("amount", type=float)
        mode = request.form.get("mode")
        if amount is None or not 0 < amount <= 1e12 or mode not in ("Online", "Cash", "Cheque"):
            abort(400)
        execute("INSERT INTO transactions (customer, amount, mode, flag) VALUES (?,?,?,?)",
                (text("customer"), amount, mode, check_transaction(amount, mode)))
        return redirect(url_for("transactions"))
    return page("""
    <h1>Transaction Monitoring</h1>
    <form class="box" method="post">
     <input name="customer" placeholder="Customer name" required>
     <input type="number" step="0.01" min="0.01" name="amount" placeholder="Amount" required>
     <select name="mode"><option>Online</option><option>Cash</option><option>Cheque</option></select>
     <button>Record</button>
    </form>
    <div class="scroll"><table><tr><th>Customer</th><th>Amount</th><th>Mode</th><th>Alert</th><th>Review</th></tr>
    {% for t in rows %}<tr><td>{{ t.customer }}</td><td>{{ "{:,.2f}".format(t.amount) }}</td><td>{{ t.mode }}</td>
    <td class="{{ 'bad' if t.flag }}">{{ t.flag or 'None' }}</td>
    <td>{% if t.flag and not t.reviewed %}<form method="post" action="/transactions/{{ t.id }}/review"><button>Mark Reviewed</button></form>
    {% elif t.reviewed %}Reviewed{% else %}-{% endif %}</td></tr>{% endfor %}</table></div>
    """, rows=query("SELECT * FROM transactions ORDER BY id DESC"))


@app.post("/transactions/<int:item>/review")
def review(item):
    execute("UPDATE transactions SET reviewed=1 WHERE id=? AND flag!=''", (item,))
    return redirect(url_for("transactions"))


@app.route("/compliance", methods=["GET", "POST"])
def compliance():
    if request.method == "POST":
        try:
            due = date.fromisoformat(request.form["due"]).isoformat()
        except ValueError:
            abort(400)
        execute("INSERT INTO compliance (requirement, due) VALUES (?,?)", (text("requirement"), due))
        return redirect(url_for("compliance"))
    return page("""
    <h1>Compliance Checklist</h1>
    <form class="box" method="post">
     <input name="requirement" placeholder="Requirement" required>
     <input type="date" name="due" required>
     <button>Add</button>
    </form>
    <div class="scroll"><table><tr><th>Requirement</th><th>Due Date</th><th>Status</th></tr>
    {% for c in rows %}<tr><td>{{ c.requirement }}</td><td>{{ c.due }}</td>
    <td><form class="box" method="post" action="/compliance/{{ c.id }}"><select name="status">
    {% for s in statuses %}<option {{ 'selected' if s == c.status }}>{{ s }}</option>{% endfor %}
    </select><button>Update</button></form></td></tr>{% endfor %}</table></div>
    """, rows=query("SELECT * FROM compliance ORDER BY due"), statuses=STATUSES)


@app.post("/compliance/<int:item>")
def update_compliance(item):
    status = request.form["status"]
    if status not in STATUSES:
        abort(400)
    execute("UPDATE compliance SET status=? WHERE id=?", (status, item))
    return redirect(url_for("compliance"))


init_db()

if __name__ == "__main__":
    app.run()
