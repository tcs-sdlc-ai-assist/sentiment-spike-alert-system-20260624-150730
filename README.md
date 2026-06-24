# Sentiment Spike Alert System

A system to detect and alert Support Leads when negative sentiment spikes are detected in customer reviews, with configurable thresholds, per-account isolation, and accessible dashboard display.

---

## Features

- **Negative Sentiment Spike Detection:** Detects spikes in negative sentiment from customer reviews using configurable thresholds and time windows.
- **Alert Generation & Audit Logging:** Generates and records alerts with review count, severity, and metadata. All alert operations are audit-logged.
- **Accessible Dashboard:** Alerts are displayed in a dashboard under an alert history section, visible only to authorized users of the relevant account. Fully accessible (WCAG 2.1 AA).
- **Configurable Alerting:** Support Leads can adjust thresholds and time windows, with guidance for misconfiguration.
- **Error Handling:** All errors and failures are logged and surfaced to users with actionable messages.
- **Per-Account Data Isolation:** Strict enforcement of data isolation and authorization.
- **Automated Testing:** Includes tests for detection, alert generation, data isolation, and accessibility.

---

## Tech Stack

- **Backend:** FastAPI (Python 3.10+)
- **Database:** PostgreSQL (SQLAlchemy ORM, Alembic migrations)
- **Frontend:** Jinja2 templates + HTMX (no heavy frontend frameworks)
- **Testing:** pytest, pytest-cov
- **Other Tools:** pydantic, flake8, black, Sentry (optional for error logging)

---

## Setup Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/your-org/sentiment-spike-alert.git
cd sentiment-spike-alert
```

### 2. Install Dependencies

It is recommended to use a virtual environment.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the root directory:

```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/sentiment_alert
SESSION_SECRET=your-very-secret-session-key
SENTRY_DSN=your-sentry-dsn (optional)
DEFAULT_ALERT_THRESHOLD=5
DEFAULT_TIME_WINDOW_MINUTES=60
ENVIRONMENT=development
```

### 4. Run Database Migrations

```bash
alembic upgrade head
```

### 5. Start the Application

```bash
uvicorn src.main:app --reload
```

The dashboard will be available at [http://localhost:8000/](http://localhost:8000/).

---

## Usage Guide

### Dashboard

- Log in as a Support Lead or authorized user.
- View recent sentiment spike alerts in the **Alert History** section.
- Use the **Alert Configuration** form to adjust thresholds and time windows (Support Leads only).
- All configuration changes are validated and guidance is provided for misconfigurations.

### Alert Configuration

- **Threshold:** Number of negative reviews within the time window to trigger an alert (default: 5).
- **Time Window:** The period (in minutes) over which negative reviews are counted (default: 60).
- **Minimum Severity:** The minimum severity level for which alerts are shown.

### Accessibility

- All dashboard features are accessible via keyboard navigation and screen readers.
- ARIA attributes and live regions are used for dynamic content (HTMX).
- Table rows, buttons, and forms are focusable and labeled.

---

## Testing

### Run All Tests

```bash
pytest --cov=src
```

### Test Coverage

- **Sentiment spike detection:** `tests/test_sentiment.py`
- **Alert generation & data isolation:** `tests/test_alerts.py`
- **Accessibility:** `tests/test_accessibility.py`

---

## Security & Compliance

- Per-account data isolation and authorization enforced at all layers.
- All alert generation operations are audit-logged.
- Errors are logged and actionable messages are surfaced to users.
- Meets accessibility standards (WCAG 2.1 AA or better).

---

## Development Notes

- Use `black` and `flake8` for formatting and linting.
- Use Alembic for database migrations.
- Sentry integration is optional but recommended for error monitoring.

---

## Troubleshooting

- **Database Connection Errors:** Check `DATABASE_URL` and ensure PostgreSQL is running.
- **Session Errors:** Ensure `SESSION_SECRET` is set and at least 16 characters.
- **Alert Configuration Issues:** Guidance is provided in the dashboard for misconfigurations.
- **Accessibility Issues:** Run `tests/test_accessibility.py` and use browser accessibility tools.

---

## License

MIT License

---

## Contact

For support or questions, contact the project maintainer or open an issue on GitHub.