# 📒 SmartBook — Smart Phonebook System

A premium, full-stack smart phonebook web application with instant search powered by a custom **Trie + Inverted Index** engine, fuzzy matching, autocomplete, dark/light theme, authentication, and CSV/JSON import/export.

---

## 🚀 Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.x + FastAPI |
| Database | SQLite (built-in, no install needed) |
| Search Engine | Custom Trie + Inverted Index + Levenshtein Fuzzy |
| Frontend | Vanilla HTML5 / CSS3 / JavaScript (SPA) |
| Auth | PBKDF2 password hashing + session tokens |
| Server | Uvicorn (ASGI) |

---

## 📁 Project Structure

```
search_engine/
├── app/
│   ├── __init__.py
│   ├── database.py        # SQLite connection & schema init
│   ├── auth.py            # Password hashing & session management
│   ├── models.py          # Pydantic request/response validation
│   ├── search.py          # Trie + Inverted Index + Levenshtein engine
│   └── routes/
│       ├── auth_routes.py    # /api/auth/* endpoints
│       └── contact_routes.py # /api/contacts/* endpoints
├── static/
│   ├── index.html         # Single Page Application
│   ├── css/style.css      # Premium responsive UI
│   └── js/
│       ├── api.js         # Fetch wrapper + toast system
│       ├── auth.js        # Login/signup controller
│       └── app.js         # Dashboard, search, CRUD logic
├── tests/
│   └── test_backend.py    # 10 unit tests (auth, Trie, fuzzy, index)
├── requirements.txt
├── run.py                 # Server launcher
└── README.md
```

---

## ⚙️ Setup & Running

### 1. Prerequisites
- Python 3.10+ installed
- No external database needed (SQLite is built into Python)

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Start the server
```bash
python run.py
```

### 4. Open in browser
```
http://127.0.0.1:8000
```

### 5. API Documentation (Swagger)
```
http://127.0.0.1:8000/docs
```

---

## 🔍 Search Architecture

### Trie (Prefix / Autocomplete)
- Each contact field (name, phone, email, company, tags, address) is tokenized and inserted into a character-by-character Trie.
- Searching `"jo"` instantly returns contacts matching John, Joseph, Johnson etc.
- Autocomplete suggestions are prefix lookups — O(m) time, where m = query length.

### Inverted Index
- A dictionary maps lowercased tokens → set of `contact_id`s.
- Token presence is field-weighted: **Name > Phone > Email > Company > Tags > Address**.

### Levenshtein Fuzzy Matching
- For mistyped queries (e.g. `"Jhon"` instead of `"John"`), the engine computes edit distance against vocabulary terms.
- Allowed distance: 1 for short terms (≤4 chars), 2 for longer terms.
- Fuzzy matches are scored at 50% (dist=1) or 20% (dist=2) of exact match weight.

### Relevance Scoring
Results are ranked by a weighted score:
```
Name match:    ×10 (exact) / ×5 (prefix)
Phone match:   ×8  / ×4
Email match:   ×6  / ×3
Company match: ×4  / ×2
Tags match:    ×3  / ×1.5
Address match: ×1  / ×0.5
Favorite boost: +0.5
```

---

## 📋 REST API Reference

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/signup` | Register new user |
| POST | `/api/auth/login` | Login, get session token |
| POST | `/api/auth/logout` | Invalidate session |
| GET  | `/api/auth/me` | Verify current session |

### Contacts
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/contacts` | List all contacts (filter, sort) |
| GET | `/api/contacts/search?q=` | Instant Trie+Fuzzy search |
| GET | `/api/contacts/suggestions?q=` | Autocomplete prefix suggestions |
| GET | `/api/contacts/tags` | All unique categories |
| GET | `/api/contacts/export?format=json\|csv` | Export contacts |
| POST | `/api/contacts` | Create contact |
| POST | `/api/contacts/import` | Import JSON/CSV file |
| PUT | `/api/contacts/{id}` | Update contact |
| DELETE | `/api/contacts/{id}` | Delete contact |
| POST | `/api/contacts/{id}/favorite` | Toggle favorite |

---

## ✅ Running Tests

```bash
python tests/test_backend.py
```

**Test Coverage:**
- Password hashing & verification
- Trie insert, prefix search, deletion
- Levenshtein distance calculation
- Tokenizer correctness
- Exact, prefix, and fuzzy search on `UserSearchIndex`
- Autocomplete suggestions
- Contact un-indexing

---

## ✨ Features

- 🔐 **Authentication** — Secure PBKDF2 password hashing, 7-day session tokens
- ⚡ **Instant Search** — Sub-millisecond Trie/Inverted Index with relevance scoring
- 🔤 **Fuzzy Matching** — Handles typos via Levenshtein distance
- 💡 **Autocomplete** — Real-time prefix suggestions as you type
- ⏱️ **Debounced Input** — 150ms autocomplete / 250ms search debounce
- ⭐ **Favorites** — Star contacts for quick access
- 🏷️ **Tag Filtering** — Sidebar category navigation
- 📤 **Import/Export** — JSON & CSV with drag-and-drop upload
- 🌗 **Dark/Light Mode** — Smooth theme toggle, persisted in localStorage
- 📱 **Responsive** — Mobile-friendly grid + list layout toggle
- 🚫 **Duplicate Detection** — Blocks duplicate name+phone combos
- ✅ **Validation** — Pydantic schemas for all API inputs

---

## 📝 Contact Fields

| Field | Required | Notes |
|-------|----------|-------|
| Name | ✅ | 1–100 characters |
| Phone | ✅ | Digits, spaces, `+`, `-`, `()` |
| Email | ❌ | Standard email format |
| Company | ❌ | Up to 100 characters |
| Address | ❌ | Up to 200 characters |
| Tags | ❌ | Comma-separated (e.g. `Work, Friend`) |
| Favorite | ❌ | Boolean toggle |

---

## 🗄️ Database Schema

**SQLite** — stored as `contacts.db` in the project root (auto-created on first run).

- `users` — id, username, password_hash, salt, created_at
- `sessions` — token, user_id, expires_at
- `contacts` — id, user_id, name, phone, email, company, address, tags, is_favorite, created_at, updated_at
