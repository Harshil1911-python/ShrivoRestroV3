# Shrivo

Local-first restaurant billing POS. Currency: **AED**. Sharp corners. Dark UI.

## Default login

| Role    | Email               | Password    |
|---------|---------------------|-------------|
| Console | console@shrivo.com  | Shrivo@1234 |

Console can open **Users** and create **billing** / **accountant** accounts.

## Run

```bash
pip install -r requirements.txt
python app.py
# open http://127.0.0.1:5000
```

`debug` is **off** by default so you never see the Werkzeug “Console Locked / PIN” screen.

## Structure

```
templates/          # All HTML pages (served as plain files, not Jinja)
  index.html
  login.html
  console.html      # Dashboard, products, inventory, orders, staff
  billing.html      # POS counter
  accountant.html
  users.html
static/
  assets/           # CSS, logo
  js/Db.js          # IndexedDB + auth
app.py
```

## Features fixed / polished

- **No Werkzeug PIN**: debug debugger disabled; HTML served without Jinja so JS template literals never crash the page
- **Goods dropdown**: smooth open/close animation for Products / Inventory / Product log
- **Search**: Ctrl/Cmd+K opens a proper search overlay (elastic fuzzy match across products, orders, staff). Products page search bar also uses elastic match
- Login visual panel no longer depends on missing `image1.jpg`… files

## Design

- `border-radius: 0`
- Accent `#1800AD`, background `#101010`
