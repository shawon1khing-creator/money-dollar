import os, sqlite3, secrets
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "DEV-ONLY-change-this-before-deploying")
DB = os.environ.get("DATABASE", "mones_dollar.sqlite3")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower()
OWNER_SHARE = 70
USER_POOL_SHARE = 30

def conn():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    c = g.pop("db", None)
    if c: c.close()

def init_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL,
      name TEXT NOT NULL, password_hash TEXT NOT NULL,
      referral_code TEXT UNIQUE NOT NULL, referred_by TEXT,
      balance_paisa INTEGER NOT NULL DEFAULT 0,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS revenue(
      id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL,
      gross_paisa INTEGER NOT NULL, costs_paisa INTEGER NOT NULL DEFAULT 0,
      net_paisa INTEGER NOT NULL, owner_paisa INTEGER NOT NULL,
      pool_paisa INTEGER NOT NULL, note TEXT,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS transactions(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      kind TEXT NOT NULL, amount_paisa INTEGER NOT NULL, note TEXT NOT NULL,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS withdrawals(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      amount_paisa INTEGER NOT NULL, method TEXT NOT NULL, account TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS daily_claims(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      claim_date TEXT NOT NULL DEFAULT (date('now')), UNIQUE(user_id, claim_date)
    );
    """)
    columns = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
    if "points_balance" not in columns:
        c.execute("ALTER TABLE users ADD COLUMN points_balance INTEGER NOT NULL DEFAULT 0")
    c.execute("""
    CREATE TABLE IF NOT EXISTS exchanges(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL,
      points INTEGER NOT NULL,
      amount_paisa INTEGER NOT NULL,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    c.commit(); c.close()

@app.before_request
def setup():
    init_db()

def current_user():
    if not session.get("uid"): return None
    return conn().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def inner(*a, **kw):
        if not current_user(): return redirect(url_for("login"))
        return fn(*a, **kw)
    return inner

def admin_required(fn):
    @wraps(fn)
    def inner(*a, **kw):
        u = current_user()
        if not u or not ADMIN_EMAIL or u["email"].lower() != ADMIN_EMAIL:
            flash("Admin access নেই। ADMIN_EMAIL সেটিংস যাচাই করুন।")
            return redirect(url_for("dashboard"))
        return fn(*a, **kw)
    return inner

@app.route("/")
def home():
    return render_template("home.html", user=current_user())

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        name = request.form.get("name","").strip() or email.split("@")[0]
        pw = request.form.get("password","")
        confirm = request.form.get("confirm","")
        if "@" not in email or "." not in email.split("@")[-1]:
            flash("সঠিক email দিন।")
        elif len(pw) < 8:
            flash("Password কমপক্ষে ৮ অক্ষরের হতে হবে।")
        elif pw != confirm:
            flash("দুইটি password মিলছে না।")
        else:
            c = conn()
            ref = request.args.get("ref","").strip().upper()
            parent = c.execute("SELECT referral_code FROM users WHERE referral_code=?", (ref,)).fetchone() if ref else None
            code = secrets.token_urlsafe(6)[:8].upper()
            try:
                cur = c.execute("INSERT INTO users(email,name,password_hash,referral_code,referred_by) VALUES(?,?,?,?,?)",
                    (email,name,generate_password_hash(pw),code,parent["referral_code"] if parent else None))
                c.commit(); session.clear(); session["uid"] = cur.lastrowid
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("এই email দিয়ে account আছে। Login করুন।")
    return render_template("auth.html", mode="register", user=current_user())

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = conn().execute("SELECT * FROM users WHERE email=?", (request.form.get("email","").strip().lower(),)).fetchone()
        if u and check_password_hash(u["password_hash"], request.form.get("password","")):
            session.clear(); session["uid"] = u["id"]
            return redirect(url_for("dashboard"))
        flash("Email অথবা password ভুল।")
    return render_template("auth.html", mode="login", user=current_user())

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    u = current_user(); c = conn()
    tx = c.execute("SELECT * FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT 10",(u["id"],)).fetchall()
    wd = c.execute("SELECT * FROM withdrawals WHERE user_id=? ORDER BY id DESC LIMIT 5",(u["id"],)).fetchall()
    ref_count = c.execute("SELECT COUNT(*) n FROM users WHERE referred_by=?",(u["referral_code"],)).fetchone()["n"]
    return render_template("dashboard.html", user=u, tx=tx, withdrawals=wd, referrals=ref_count)

@app.route("/daily-bonus", methods=["POST"])
@login_required
def daily_bonus():
    # No cash reward is generated from ad clicks. This is a small demo check-in only.
    u = current_user(); c = conn()
    try:
        c.execute("INSERT INTO daily_claims(user_id) VALUES(?)",(u["id"],))
        # Keep demo check-in disabled financially: 0 paisa until owner configures a funded budget.
        amount = 0
        if amount:
            c.execute("UPDATE users SET balance_paisa=balance_paisa+? WHERE id=?",(amount,u["id"]))
            c.execute("INSERT INTO transactions(user_id,kind,amount_paisa,note) VALUES(?,?,?,?)",
                      (u["id"],"bonus",amount,"Daily check-in"))
        c.commit(); flash("Daily check-in complete. Cash bonus is not enabled in this demo.")
    except sqlite3.IntegrityError:
        flash("আজকের check-in ইতিমধ্যে হয়েছে।")
    return redirect(url_for("dashboard"))


@app.route("/exchange", methods=["POST"])
@login_required
def exchange():
    try:
        points = int(request.form.get("points", "0"))
    except ValueError:
        points = 0

    if points < 100 or points % 100 != 0:
        flash("কমপক্ষে ১০০ Points এবং ১০০-এর গুণিতক দিতে হবে।")
        return redirect(url_for("dashboard"))

    amount_paisa = (points // 100) * 2000
    c = conn()

    try:
        c.execute("BEGIN IMMEDIATE")
        u = c.execute(
            "SELECT * FROM users WHERE id=?", (session["uid"],)
        ).fetchone()

        if not u or u["points_balance"] < points:
            c.rollback()
            flash("পর্যাপ্ত Points নেই।")
            return redirect(url_for("dashboard"))

        total_pool = c.execute(
            "SELECT COALESCE(SUM(pool_paisa),0) FROM revenue"
        ).fetchone()[0]
        used_pool = c.execute(
            "SELECT COALESCE(SUM(amount_paisa),0) FROM exchanges"
        ).fetchone()[0]

        if total_pool - used_pool < amount_paisa:
            c.rollback()
            flash("Reward Pool-এ পর্যাপ্ত verified টাকা নেই।")
            return redirect(url_for("dashboard"))

        c.execute(
            "UPDATE users SET points_balance=points_balance-?, "
            "balance_paisa=balance_paisa+? WHERE id=?",
            (points, amount_paisa, u["id"])
        )
        c.execute(
            "INSERT INTO exchanges(user_id,points,amount_paisa) VALUES(?,?,?)",
            (u["id"], points, amount_paisa)
        )
        c.execute(
            "INSERT INTO transactions(user_id,kind,amount_paisa,note) "
            "VALUES(?,?,?,?)",
            (u["id"], "exchange", amount_paisa,
             f"Converted {points} Points to ৳{amount_paisa/100:.2f}")
        )
        c.commit()
        flash(f"{points} Points থেকে ৳{amount_paisa/100:.2f} সফলভাবে যোগ হয়েছে।")

    except Exception:
        c.rollback()
        flash("Exchange করা যায়নি। আবার চেষ্টা করুন।")

    return redirect(url_for("dashboard"))


@app.route("/withdraw", methods=["POST"])
@login_required
def withdraw():
    u = current_user()
    try: amount = int(request.form.get("amount_taka","0")) * 100
    except ValueError: amount = 0
    method = request.form.get("method","")
    account = request.form.get("account","").strip()
    if amount < 15000 or method not in ("bKash","Nagad") or len(account) < 8:
        flash("Minimum withdrawal ৳150। bKash/Nagad এবং সঠিক নম্বর দিন।")
        return redirect(url_for("dashboard"))
    c = conn()
    if u["balance_paisa"] < amount:
        flash("পর্যাপ্ত balance নেই।")
        return redirect(url_for("dashboard"))
    c.execute("UPDATE users SET balance_paisa=balance_paisa-? WHERE id=?",(amount,u["id"]))
    c.execute("INSERT INTO withdrawals(user_id,amount_paisa,method,account) VALUES(?,?,?,?)",
              (u["id"],amount,method,account))
    c.execute("INSERT INTO transactions(user_id,kind,amount_paisa,note) VALUES(?,?,?,?)",
              (u["id"],"withdrawal",-amount,method+" withdrawal request"))
    c.commit(); flash("Withdrawal request জমা হয়েছে; admin review না হওয়া পর্যন্ত টাকা পাঠানো হবে না।")
    return redirect(url_for("dashboard"))

@app.route("/referral")
@login_required
def referral():
    u = current_user()
    link = request.url_root.rstrip("/") + "/register?ref=" + u["referral_code"]
    return render_template("referral.html", user=u, link=link)

@app.route("/admin")
@login_required
@admin_required
def admin():
    c = conn()
    revenue = c.execute("SELECT COALESCE(SUM(gross_paisa),0) gross, COALESCE(SUM(costs_paisa),0) costs, COALESCE(SUM(net_paisa),0) net, COALESCE(SUM(owner_paisa),0) owner, COALESCE(SUM(pool_paisa),0) pool FROM revenue").fetchone()
    requests = c.execute("SELECT w.*,u.email FROM withdrawals w JOIN users u ON u.id=w.user_id ORDER BY w.id DESC LIMIT 100").fetchall()
    records = c.execute("SELECT * FROM revenue ORDER BY id DESC LIMIT 20").fetchall()
    users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
    return render_template("admin.html", user=current_user(), revenue=revenue, requests=requests, records=records, users=users)

@app.route("/admin/revenue", methods=["POST"])
@login_required
@admin_required
def add_revenue():
    # Admin enters finalized, verifiable ad-network report values in whole taka.
    try:
        gross = int(request.form.get("gross","0")) * 100
        costs = int(request.form.get("costs","0")) * 100
    except ValueError:
        flash("Amount সঠিক নয়।"); return redirect(url_for("admin"))
    if gross <= 0 or costs < 0 or costs > gross:
        flash("Gross amount ও cost যাচাই করুন।"); return redirect(url_for("admin"))
    net = gross - costs
    owner = net * OWNER_SHARE // 100
    pool = net - owner
    note = request.form.get("note","Verified ad network settlement").strip()[:200]
    c = conn()
    c.execute("INSERT INTO revenue(source,gross_paisa,costs_paisa,net_paisa,owner_paisa,pool_paisa,note) VALUES(?,?,?,?,?,?,?)",
              ("Manual verified report",gross,costs,net,owner,pool,note))
    c.commit()
    flash(f"রেকর্ড হয়েছে: Owner ৳{owner/100:.2f} (70%), Reward Pool ৳{pool/100:.2f} (30%).")
    return redirect(url_for("admin"))

@app.route("/admin/withdrawal/<int:wid>/<action>", methods=["POST"])
@login_required
@admin_required
def review_withdrawal(wid, action):
    if action not in ("paid","rejected"): return redirect(url_for("admin"))
    c=conn(); w=c.execute("SELECT * FROM withdrawals WHERE id=?",(wid,)).fetchone()
    if w and w["status"]=="pending":
        if action=="rejected":
            c.execute("UPDATE users SET balance_paisa=balance_paisa+? WHERE id=?",(w["amount_paisa"],w["user_id"]))
            c.execute("INSERT INTO transactions(user_id,kind,amount_paisa,note) VALUES(?,?,?,?)",
                      (w["user_id"],"refund",w["amount_paisa"],"Rejected withdrawal refunded"))
        c.execute("UPDATE withdrawals SET status=? WHERE id=?",(action,wid)); c.commit()
    return redirect(url_for("admin"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)), debug=False)
