# Personal Portfolio Website with Dynamic Admin Panel

A full-stack personal portfolio for an Engineering (ECE) student. Every section of
the public site is driven by the database and managed from a customized Django admin
panel — add, edit, reorder, publish/unpublish or delete content without touching code.

- **Backend:** Python, Django 5.2 (LTS), SQLite
- **Frontend:** Django templates, HTML, CSS, vanilla JavaScript (no frameworks)
- **Admin panel:** Customized Django admin (`/admin/`)
- **Media:** Django media files (project images, resume)

---

## Features

**Public website** (`/`)

| Section | Source | Notes |
| --- | --- | --- |
| Hero | Site profile | Name, headline, intro, location; contact / projects / resume actions |
| About | Site profile | Free-text background with paragraphs |
| Education | Education | Timeline; blank end date shows "Present" |
| Skills | Skill | Grouped by category; optional level shown only when set |
| Projects | Project | Cards with image (or generated placeholder), tech tags, status, featured badge, optional GitHub / live demo links |
| Project detail | Project | `/projects/<slug>/` — full description, image, tags, links |
| Internships | Internship | Timeline with role, organization, dates |
| Certifications | Certification | Issuer, date, optional credential link |
| Achievements | Achievement | Title, date, description |
| Resume | Site profile | Download band + header button, only when a file is uploaded |
| Contact | Site profile | Email, phone, GitHub, LinkedIn, other profile link |

Sections with no entries (and Resume without a file) are hidden automatically, and
the navigation only links to sections that have content.

**Admin dashboard** (`/admin/`)

- Secure login/logout using Django's authentication (`createsuperuser` to create the owner account).
- **Site profile** — a single edit page (no add/delete) for identity, About text, contact details and resume upload.
- **Projects** — add/edit/delete; fields: title, slug (auto from title), description, image, technologies, category, GitHub URL, live demo URL, date, status (Completed / In progress / Planned), featured, published, display order. The list view has an inline thumbnail preview, search, filters and inline-editable order/featured/published.
- **Skills** — add/edit/delete; fields: name, category, description, optional level (1–100), display order.
- **Education, Certifications, Internships, Achievements** — full add/edit/delete with inline-editable display order.
- "View on site" button on each object opens the live page for previewing changes.

All changes appear on the public site on the next page load — no build step, no
restart.

---

## Project structure

```
.
├── AGENTS.md                  # Instructions for AI coding agents
├── .opencode/                 # Agent definitions, skills, commands
├── .venv/                     # Local virtual environment (not committed)
├── portfolio_project/         # Django project (settings, root URLs, WSGI/ASGI)
├── portfolio/                 # Portfolio app
│   ├── models.py              # SiteProfile, Project, Skill, Education, Certification, Internship, Achievement
│   ├── admin.py               # Admin dashboard configuration
│   ├── views.py               # Public views
│   ├── urls.py                # App URLs
│   ├── tests.py               # Automated test suite
│   ├── migrations/
│   └── templatetags/          # SVG icon tag
├── templates/                 # base.html + portfolio/home.html, project_detail.html, partials/
├── static/                    # css/styles.css, js/main.js, favicon.svg
├── media/                     # Uploaded images and resume (created at runtime, not committed)
├── manage.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Getting started

Requires Python 3.11+ (developed on 3.11 with Django 5.2).

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

**macOS / Linux**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Then open:

- Public site: <http://127.0.0.1:8000/>
- Admin panel: <http://127.0.0.1:8000/admin/>

The database ships empty: the public site shows a "ready to fill in" state until you
add your profile and content from the admin panel. Nothing is invented or pre-filled.

### Run the tests

```powershell
.\.venv\Scripts\python.exe manage.py test portfolio
```

---

## Editing content (admin quick guide)

1. **Site profile** → fill in name, headline, intro, about, contact details; upload your resume (PDF/DOC/DOCX).
2. **Projects** → *Add project*. Give it a title, description, date and status. Upload a real image if you have one (max 5 MB). Add comma-separated technologies. Leave GitHub / live demo blank if they don't exist — the buttons are then not rendered.
3. **Skills** → add skills, pick a category and display order. Level is optional.
4. **Education / Internships** → leave the end date blank if ongoing.
5. **Certifications / Achievements** → add when you have verified details.
6. Use the **Order** column directly in any list view, then click **Save**, to reorder items. Lower numbers appear first. Featured projects are always listed before non-featured ones.
7. Untick **Published** on a project to hide it from the public site (its detail page returns 404).
8. Use **VIEW SITE** in the admin header (or "View on site" on a project) to preview.

---

## Design notes

- Dark, high-contrast engineering aesthetic: deep charcoal/navy backgrounds, off-white
  text, muted slate secondary text, electric-cyan accent, restrained lime highlights.
- Design tokens (colour, spacing, type, radius, container) are CSS custom properties at
  the top of `static/css/styles.css`.
- Mobile-first; the navigation collapses into an accessible menu below 1000 px.
- Accessibility: semantic landmarks, skip link, visible focus rings, `aria-expanded`
  on the menu toggle, `aria-current` scroll-spy state, status labels as text (not colour
  alone), `prefers-reduced-motion` support, reserved image aspect ratios, lazy loading
  for project images.
- JavaScript is progressive enhancement only (mobile menu + scroll spy): the site works
  without it.

---

## Deployment notes (not yet performed)

This repository is set up for local development. Before going live:

1. Set environment variables: `DJANGO_SECRET_KEY` (long random value), `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=yourdomain.com`.
2. Serve with a production WSGI server (e.g. Gunicorn) behind a reverse proxy, and serve static files with WhiteNoise or the web server. Run `collectstatic`.
3. Uploaded media (`media/`) must be served by the web server or object storage; Django only serves it in development.
4. Use HTTPS and review `python manage.py check --deploy`.
5. SQLite is fine for a personal site; switching to PostgreSQL later only requires updating `DATABASES`.

Not included yet (listed as future enhancements in the brief): a custom-designed
dashboard beyond customized Django admin, dark/light toggle, analytics, contact form
with email notifications, blog, themes, drag-and-drop ordering.

---

## Notes

- Without JavaScript the menu button is hidden and the navigation links are shown
  expanded in the header (a one-line script adds a `js` class to `<html>`; a
  `html:not(.js)` CSS fallback covers the script-disabled case).
- The admin login page is Django's stock template; an automated accessibility audit
  (axe-core) reports one moderate finding there (`page-has-heading-one`), which comes
  from Django itself. The public pages pass with zero violations at mobile and desktop.
