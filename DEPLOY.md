# Deploying LUMA to PythonAnywhere (free tier)

This gets your shop live at `https://YOURUSERNAME.pythonanywhere.com`, publicly
accessible, for free — with your SQLite database and uploaded product images
persisting across restarts.

> Replace **YOURUSERNAME** everywhere below with your actual PythonAnywhere username.

---

## Part 1 — Put the code on GitHub

Your secrets never go to GitHub: `.env`, `shop.db`, `venv/`, and uploaded images
are all gitignored. Only source code is pushed.

1. Create a new repository on https://github.com/new
   - Name it e.g. `luma-shop`
   - **Public** is fine (no secrets are committed). Choose Private if you prefer;
     you'll then need a GitHub access token when cloning on PythonAnywhere.
   - Do **not** add a README/.gitignore there (this repo already has them).

2. From your Mac, in the project folder, push (the local repo is already set up):
   ```bash
   cd /Users/saketsaurabh/projects/python/site-shop
   git remote add origin https://github.com/YOURGITHUBNAME/luma-shop.git
   git branch -M main
   git push -u origin main
   ```

---

## Part 2 — Set up PythonAnywhere

1. Sign up for a free account at https://www.pythonanywhere.com (the
   "Beginner" plan, $0).

2. Open a **Bash console** (Consoles tab → "Bash") and clone your repo:
   ```bash
   git clone https://github.com/YOURGITHUBNAME/luma-shop.git site-shop
   cd site-shop
   ```

3. Create a virtualenv and install dependencies (use the newest Python that PA
   offers, e.g. 3.10/3.11/3.13 — all work):
   ```bash
   python3.10 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

4. **Create the `.env` file on the server** (this holds your real secrets and
   lives only here — it is not in git). Run:
   ```bash
   python3 - <<'PY'
   import secrets
   with open(".env", "w") as f:
       f.write(f"SECRET_KEY={secrets.token_hex(32)}\n")
       f.write("ADMIN_USERNAME=admin\n")
       f.write("ADMIN_PASSWORD=CHANGE-ME-to-your-password\n")
   print("Wrote .env — now edit ADMIN_PASSWORD")
   PY
   ```
   Then edit the password: `nano .env` → set `ADMIN_PASSWORD=` to the password
   you want → Ctrl-O, Enter, Ctrl-X. (Use the strong one you chose locally, or a
   new one.)

5. **Initialize the database** (and optionally load the demo products). With the
   virtualenv still active and `.env` in place:
   ```bash
   python3 -c "from app import init_db; init_db()"   # creates tables + admin
   python3 seed.py                                     # OPTIONAL: 12 demo products
   ```
   (The admin account is created using the password from your `.env`.)

---

## Part 3 — Configure the web app

1. Go to the **Web** tab → "Add a new web app" → **Manual configuration**
   (not the "Flask" quick option) → pick the **same Python version** you used for
   the venv.

2. **Virtualenv**: in the "Virtualenv" section, enter:
   ```
   /home/YOURUSERNAME/site-shop/venv
   ```

3. **WSGI file**: click the WSGI configuration file link (e.g.
   `/var/www/YOURUSERNAME_pythonanywhere_com_wsgi.py`), delete everything in it,
   and paste the contents of `wsgi_pythonanywhere.py` from this repo — changing
   `YOURUSERNAME` to yours. Save.

4. **Static files** (so CSS and product images load fast): in the "Static files"
   section add a mapping:
   | URL        | Directory                                  |
   |------------|--------------------------------------------|
   | `/static/` | `/home/YOURUSERNAME/site-shop/static`      |

5. Click the big green **Reload** button.

Your site is now live at **https://YOURUSERNAME.pythonanywhere.com** 🎉
Admin login: `https://YOURUSERNAME.pythonanywhere.com/admin/login`

---

## Updating the site later

When you change code locally:
```bash
# on your Mac
git add -A && git commit -m "your change" && git push
```
```bash
# in a PythonAnywhere Bash console
cd ~/site-shop && git pull
```
Then click **Reload** on the Web tab. (If you changed `requirements.txt`, also
`source venv/bin/activate && pip install -r requirements.txt` first.)

---

## Things to remember

- **Free web apps expire every 3 months.** PythonAnywhere emails you; just log in
  and click "Run until 3 months from today" on the Web tab to keep it alive.
- **Back up your data.** Download `shop.db` occasionally (Files tab) — it holds all
  orders and customer accounts.
- **Storage is ~512 MB** on the free tier — fine for a demo; lots of large product
  images will eventually fill it.
- **Checkout takes no real payment** — it only records orders. Keep it that way on a
  public site unless you integrate a real, secured payment provider.
- **Custom domain** (e.g. yourshop.com) requires a paid PythonAnywhere plan; the
  free `.pythonanywhere.com` subdomain is public and shareable as-is.
