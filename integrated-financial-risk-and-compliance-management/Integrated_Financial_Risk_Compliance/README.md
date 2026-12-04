# Integrated Financial Risk and Compliance Management

Python (Flask) + SQLite web application.

## Run
1. Install Python 3.
2. Open a terminal in this folder.
3. pip install -r requirements.txt
4. python app.py
5. Open http://127.0.0.1:5000

## Modules
- Dashboard: open and high risks, alerts, compliance score, overdue items
- Risks: score = likelihood x impact (High >= 15, Medium >= 8, else Low)
- Transactions: flags amounts >= 1,000,000 and cash >= 200,000
- Compliance: requirements with due dates and status

Thresholds are demo values, not legal or regulatory rules.
