# Money -$ (starter)

এটি Flask-ভিত্তিক mobile-friendly website starter। এতে email/password signup/login, user dashboard, referral link, daily check-in tracker, bKash/Nagad withdrawal request, admin withdrawal review এবং verified ad revenue-এর 70/30 হিসাব আছে।

## Termux-এ চালানো

```bash
pkg update -y && pkg upgrade -y
pkg install python git -y
cd ~/MONES-DOLLAR
python -m pip install -r requirements.txt
export SECRET_KEY='একটি-লম্বা-এলোমেলো-secret'
export ADMIN_EMAIL='তোমার-admin-email@example.com'
python app.py
```

Browser-এ `http://127.0.0.1:5000` খুলুন।

## Admin

যে email `ADMIN_EMAIL`-এ সেট করবেন, সেই email দিয়ে user account খুলে login করলে `/admin` ব্যবহার করতে পারবে। Production-এ secret environment variable হিসেবে সেট করুন; default secret ব্যবহার করবেন না।

## 70/30 হিসাব

Admin dashboard-এ ad network থেকে **বাস্তবে পাওয়া এবং যাচাই করা** gross revenue ও costs লিখুন। App net revenue-এর 70% owner share এবং 30% reward pool হিসেবে হিসাব রাখে। Reward pool স্বয়ংক্রিয়ভাবে user-দের দেয় না; funded budget, fraud controls, eligibility এবং payout rules যাচাই করে আলাদা করে implement করতে হবে।

## গুরুত্বপূর্ণ launch checklist

- Ad network-এর লিখিত policy-তে incentivized traffic/cash reward অনুমোদিত কি না নিশ্চিত করুন। অনেক ad network ad click বা view-এর বিনিময়ে cash reward নিষিদ্ধ করে। অনুমোদন ছাড়া ad click/view incentivize করবেন না; নিজের ad-এ click করবেন না।
- এই starter-এ live ad SDK, real bKash/Nagad disbursement API, email verification, forgot-password email, OTP, spin game, leaderboard, push notifications, support ticket বা production fraud detection নেই।
- Withdrawal request শুধু pending request তৈরি করে। Admin "Mark paid" চাপলে সেটি manual payment complete হয়েছে বলে mark হয়; এটি bKash/Nagad-এ টাকা পাঠায় না।
- Production deployment-এর আগে HTTPS, CSRF protection, rate limiting, email verification/reset, privacy policy, terms, age/eligibility checks, database backups, audit log, payout reconciliation এবং security review যোগ করুন।
- Gmail-এর password কখনো সংগ্রহ করবেন না। Email/password login-এ user নিজের app password তৈরি করে; Google OAuth আলাদা করে configure করতে হবে।
