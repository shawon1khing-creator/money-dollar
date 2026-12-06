from pathlib import Path

p = Path("app.py")
s = p.read_text()

# Add a separate points wallet to existing users
old = '    c.commit(); c.close()'
new = '''    columns = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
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
    c.commit(); c.close()'''

assert old in s, "Database location not found"
s = s.replace(old, new, 1)

# Add the points exchange route
marker = '@app.route("/withdraw", methods=["POST"])'
route = '''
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


'''
assert marker in s, "Withdrawal route not found"
s = s.replace(marker, route + marker, 1)
p.write_text(s)

# Replace dashboard page
dashboard = r'''{% extends "base.html" %}
{% block body %}

<section class="dash">
  <div>
    <span class="tag">MONES-$ USER WALLET</span>
    <h1>Hello, {{user["name"]}}</h1>
    <p>{{user["email"]}}</p>
  </div>
</section>

<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:20px 0">
  <div style="background:#183d70;color:white;padding:20px 12px;border-radius:16px;text-align:center">
    <small>⭐ POINTS WALLET</small>
    <h2 style="font-size:27px;margin:12px 0">{{user["points_balance"]}}</h2>
    <small>Points</small>
  </div>
  <div style="background:#087f5b;color:white;padding:20px 12px;border-radius:16px;text-align:center">
    <small>💵 REAL MONEY</small>
    <h2 style="font-size:27px;margin:12px 0">৳{{"%.2f"|format(user["balance_paisa"]/100)}}</h2>
    <small>Withdrawable balance</small>
  </div>
</div>

<section style="background:linear-gradient(135deg,#123d2c,#087f5b);color:white;padding:25px 16px;border-radius:20px;margin:22px 0;text-align:center">
  <h1 style="font-size:30px;margin:5px">▶ WATCH ADS</h1>
  <p>Watch approved ads and earn points</p>
  <div style="font-size:22px;font-weight:bold;margin:14px">100 Points = ৳20</div>
  <button class="btn" disabled>Ads coming soon</button>
  <p style="font-size:13px">বৈধ Rewarded Ad Network এখনো সংযুক্ত হয়নি।</p>
</section>

<section class="panel">
  <h2>🔄 Exchange Points</h2>
  <p>১০০ Points = ৳২০ Real Money</p>
  <form method="post" action="/exchange" class="fields">
    <label>Points to exchange
      <input type="number" name="points" min="100" step="100" required placeholder="যেমন 100">
    </label>
    <button class="btn">Exchange to Real Money</button>
  </form>
  <small>Exchange শুধু পর্যাপ্ত verified Reward Pool থাকলে হবে।</small>
</section>

<section class="grid">
  <article><b>👥 Referral</b><h2>{{referrals}}</h2><a href="/referral">Open referral link →</a></article>
  <article><b>🎁 Daily Check-in</b><p>Tracker only; cash reward is disabled.</p>
    <form method="post" action="/daily-bonus"><button class="btn">Check in</button></form>
  </article>
  <article><b>🏆 Leaderboard</b><p>Coming later</p></article>
  <article><b>💬 Support</b><p>Support setup before launch</p></article>
</section>

<section class="panel">
  <h2>Withdraw to bKash / Nagad</h2>
  <form method="post" action="/withdraw" class="fields">
    <label>Amount (৳)<input type="number" name="amount_taka" min="150" required></label>
    <label>Method<select name="method"><option>bKash</option><option>Nagad</option></select></label>
    <label>Wallet number<input name="account" inputmode="numeric" required></label>
    <button class="btn">Request withdrawal</button>
  </form>
  <small>Minimum ৳150. Request pending থাকবে; এখনো automatic payment চালু হয়নি।</small>
</section>

<section class="panel">
  <h2>Transactions</h2>
  {% for t in tx %}
  <div class="line">
    <span>{{t["note"]}}<small>{{t["created_at"]}}</small></span>
    <b>৳{{"%.2f"|format(t["amount_paisa"]/100)}}</b>
  </div>
  {% else %}
  <p>No transactions yet.</p>
  {% endfor %}
</section>

<section class="panel">
  <h2>Withdrawals</h2>
  {% for w in withdrawals %}
  <div class="line">
    <span>{{w["method"]}} · {{w["account"]}}</span>
    <b>{{w["status"]}} ৳{{"%.2f"|format(w["amount_paisa"]/100)}}</b>
  </div>
  {% else %}
  <p>No withdrawal requests.</p>
  {% endfor %}
</section>

{% endblock %}
'''
Path("templates/dashboard.html").write_text(dashboard)

print("MONES-$ WALLET UPDATE COMPLETE")
