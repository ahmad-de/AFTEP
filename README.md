# ATFEP Web Portal

ATFEP stands for **AgriTech Farming Expansion Program**. It is a lightweight Flask web portal for a final year Software Engineering project. It provides agricultural land information, program listings, farmer inquiries, smart land recommendations, admin inquiry handling, and a site-wide English/Urdu UI toggle.

## Features

- Public pages for home, lands, land details, programs, program details, FAQ, contact, and Pakistan land measurements
- Smart land advisor that ranks listed lands using budget, district, crop, water, and size preferences
- Admin login with session-based authentication and password hashing
- Admin dashboard for lands, programs, FAQs, filtered inquiry review, and superuser-managed admin IDs
- AI-assisted inquiry triage that classifies contact messages for faster admin review
- SQLite database with SQLAlchemy ORM
- Contact form with CSRF protection and SMTP email delivery support
- Seed script with demo lands, programs, FAQs, inquiries, one bootstrap superuser, and sample admin IDs
- Tailwind CSS styling via CDN for a professional responsive interface

## Project Structure

```text
app/
  __init__.py
  models.py
  routes.py
  forms.py
  templates/
    base.html
    home.html
    lands.html
    programs.html
    program_detail.html
    faq.html
    contact.html
    measurements.html
    login.html
    admin.html
    ai_assistant.html
    land_detail.html
  static/
    style.css
config.py
run.py
seed.py
requirements.txt
README.md
.env (local only; ignored by Git)
```

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Optional email configuration for Gmail SMTP:

Edit `.env` and set:

```text
SUPERUSER_COMPANY_ID=SUPER001
BOOTSTRAP_ADMIN_IDS=31103,31104,31105,31106,31107,31108,31109,31110,31111,31112
MAIL_USERNAME=your_gmail@gmail.com
MAIL_PASSWORD=your_gmail_app_password
MAIL_RECIPIENT=where_you_want_to_receive_inquiries@gmail.com
SUPPORT_EMAIL=public_support_email@gmail.com
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-5
OPENAI_REASONING_EFFORT=low
```

For Gmail, `MAIL_PASSWORD` should be a Google App Password, not your normal Gmail password.

If you prefer terminal environment variables instead, PowerShell examples are:

```powershell
$env:SUPERUSER_COMPANY_ID="SUPER001"
$env:BOOTSTRAP_ADMIN_IDS="31103,31104,31105,31106,31107,31108,31109,31110,31111,31112"
$env:MAIL_USERNAME="your_gmail@gmail.com"
$env:MAIL_PASSWORD="your_gmail_app_password"
$env:MAIL_RECIPIENT="where_you_want_to_receive_inquiries@gmail.com"
$env:SUPPORT_EMAIL="public_support_email@gmail.com"
$env:OPENAI_API_KEY="your_openai_api_key"
$env:OPENAI_MODEL="gpt-5"
$env:OPENAI_REASONING_EFFORT="low"
```

4. Seed the database:

```bash
python seed.py
```

5. Run the app:

```bash
python run.py
```

The app will use `atfep.db` in the project root.

## Examiner Demo Flow

After running `python seed.py` and `python run.py`:

1. Open `/setup-password`.
2. Enter company ID `SUPER001`.
3. Set any password of at least 8 characters.
4. Open `/admin/login` and sign in with `SUPER001` and the password you just created.
5. Review the dashboard, inquiry filters, land/program/FAQ management, and admin ID management.

Seeded authorized admin IDs include:

```text
31103, 31104, 31105, 31106, 31107, 31108, 31109, 31110, 31111, 31112
```

These admin IDs can also set passwords from `/setup-password` and then sign in, unless the superuser removes them.

## Admin Access

- One bootstrap superuser is created using `SUPERUSER_COMPANY_ID`
- Initial seeded admin company IDs come from `BOOTSTRAP_ADMIN_IDS`
- Admin company IDs are stored in the database, not in a Python file
- The superuser can add or remove admin IDs from the dashboard
- Passwords are intentionally empty at first and must be set through `/setup-password`

## Public Routes

- `/`
- `/lands`
- `/lands/<id>`
- `/ai-assistant` smart land advisor
- `/programs`
- `/programs/<id>`
- `/faq`
- `/contact`
- `/measurements`

## Admin Routes

- `/admin/login`
- `/setup-password`
- `/admin/logout`
- `/admin`
- `/dashboard`

## Testing

Run the test suite with:

```bash
python -m unittest discover -s tests
```

## Deployment Note

The project is designed to run locally with:

```bash
python run.py
```

Optional Gunicorn command:

```bash
gunicorn run:app
```

## Prototype Positioning

This project is best presented as a functional prototype that uses representative sample data. The smart advisor and inquiry triage features demonstrate decision-support and workflow automation on top of the sample dataset, with optional live OpenAI enhancement when an API key is configured.
