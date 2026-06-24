import pytest
from starlette.testclient import TestClient
from src.main import app

@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

def test_dashboard_accessibility_elements(client, monkeypatch):
    # Mock authentication
    def fake_get_current_user(*args, **kwargs):
        class User:
            id = 1
            email = "lead@test.com"
            full_name = "Support Lead"
            is_active = True
            role = "support_lead"
            account_id = 1
        return User()
    monkeypatch.setattr("src.services.auth.get_current_user", fake_get_current_user)

    # Mock account and alerts
    def fake_get_user_account(user, session):
        class Account:
            id = 1
            name = "Test Account"
        return Account()
    monkeypatch.setattr("src.services.auth.get_user_account", fake_get_user_account)

    def fake_get_alerts_for_account(session, account_id, limit=10):
        return []
    monkeypatch.setattr("src.services.alerts.get_alerts_for_account", fake_get_alerts_for_account)

    def fake_get_alert_config_for_account(session, account_id):
        class Config:
            threshold = 5
            time_window_minutes = 60
            min_severity = "low"
            guidance = None
        return Config()
    monkeypatch.setattr("src.services.alerts.get_alert_config_for_account", fake_get_alert_config_for_account)

    response = client.get("/")
    assert response.status_code == 200
    html = response.text

    # Check for main accessibility landmarks and ARIA attributes
    assert '<main id="main-content"' in html
    assert 'aria-labelledby="alert-history-section-title"' in html
    assert 'aria-live="polite"' in html
    assert 'tabindex="0"' in html or 'tabindex="-1"' in html
    assert '<nav aria-label="Main navigation">' in html
    assert '<table class="alert-history-table"' in html
    assert 'role="region"' in html

def test_alert_history_table_accessibility(client, monkeypatch):
    # Mock authentication
    def fake_get_current_user(*args, **kwargs):
        class User:
            id = 1
            email = "lead@test.com"
            full_name = "Support Lead"
            is_active = True
            role = "support_lead"
            account_id = 1
        return User()
    monkeypatch.setattr("src.services.auth.get_current_user", fake_get_current_user)

    # Mock account and alerts
    def fake_get_user_account(user, session):
        class Account:
            id = 1
            name = "Test Account"
        return Account()
    monkeypatch.setattr("src.services.auth.get_user_account", fake_get_user_account)

    def fake_get_alerts_for_account(session, account_id, limit=50):
        class Alert:
            triggered_at = type("dt", (), {"isoformat": lambda self: "2024-01-01T12:00:00", "strftime": lambda self, fmt: "2024-01-01 12:00:00"})()
            criteria = "Negative sentiment spike > threshold"
            review_count = 5
            severity = "high"
            metadata = {"window_start": "2024-01-01T11:00:00", "window_end": "2024-01-01T12:00:00"}
            acknowledged = False
        return [Alert()]
    monkeypatch.setattr("src.services.alerts.get_alerts_for_account", fake_get_alerts_for_account)

    response = client.get("/alerts/history")
    assert response.status_code == 200
    html = response.text

    # Table and ARIA checks
    assert '<table class="alert-history-table"' in html
    assert 'aria-describedby="alert-history-desc"' in html
    assert '<caption id="alert-history-desc"' in html
    assert 'tabindex="0"' in html
    assert 'role="status"' in html

def test_keyboard_navigation_guidance(client):
    # This is a manual test placeholder.
    # Instructions: Open the dashboard in a browser and use Tab/Shift+Tab to navigate.
    # All interactive elements (buttons, links, form fields, table rows) should be reachable and have visible focus.
    # Screen reader users should be able to navigate sections and hear ARIA labels and captions.
    assert True  # Manual test, always passes