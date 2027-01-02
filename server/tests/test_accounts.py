"""Sign in, protect and delete an account, as a visitor does."""

import ast
import re
import subprocess
import sys
from unittest.mock import Mock

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.adapter import get_adapter
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    TOTP,
    format_hotp_value,
    hotp_value,
    yield_hotp_counters_from_time,
)
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.core import mail
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import Client

from accounts.adapters import SocialAccountAdapter
from accounts.models import User

pytestmark = pytest.mark.django_db

LOGIN = "/compte/login/code/"
CONFIRM = "/compte/login/code/confirm/"


def make_user(email: str = "ada@example.org", **fields: object) -> User:
    user = User.objects.create_user(email, **fields)
    EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
    return user


def read_code() -> str:
    """Return the code of the last e-mail."""
    return re.findall(r"^[A-Z0-9]{3,4}-?[A-Z0-9]{3,4}$", mail.outbox[-1].body, re.MULTILINE)[0]


def sign_in(client: Client, email: str = "ada@example.org") -> None:
    client.post(LOGIN, {"email": email})
    response = client.post(CONFIRM, {"code": read_code()})
    assert response.status_code == 302


def make_totp(secret: str) -> str:
    return format_hotp_value(hotp_value(secret, next(yield_hotp_counters_from_time())))


def test_account_is_created_with_an_address_and_a_code(client: Client) -> None:
    response = client.post("/compte/signup/", {"email": "Ada@Example.org"})
    assert response.status_code == 302
    client.post(response["Location"], {"code": read_code()})
    page = client.get("/compte/")
    assert "ada@example.org" in page.content.decode()
    assert not User.objects.get().has_usable_password()


def test_sign_in_with_a_code(client: Client) -> None:
    make_user()
    sign_in(client)
    assert client.get("/compte/").status_code == 200


def test_code_is_refused_after_three_errors(client: Client) -> None:
    make_user()
    client.post(LOGIN, {"email": "ada@example.org"})
    code = read_code()
    for _ in range(3):
        client.post(CONFIRM, {"code": "WRONG1"})
    client.post(CONFIRM, {"code": code})
    assert client.get("/compte/").status_code == 302


def test_sign_in_does_not_tell_whether_the_account_exists(client: Client) -> None:
    make_user()
    answers = [
        client.post(LOGIN, {"email": email}) for email in ("ada@example.org", "no@example.org")
    ]
    assert answers[0]["Location"] == answers[1]["Location"]


def test_too_many_codes_are_refused() -> None:
    make_user()
    answers = [Client().post(LOGIN, {"email": "ada@example.org"}).status_code for _ in range(4)]
    assert answers == [302, 302, 302, 200]  # the last one is an error on the form
    assert len(mail.outbox) == 3


def test_account_page_needs_an_account(client: Client) -> None:
    assert client.get("/compte/")["Location"].startswith("/compte/login/")


def test_second_factor_is_asked_and_its_secret_is_encrypted(client: Client) -> None:
    user = make_user()
    secret = "JBSWY3DPEHPK3PXP"
    TOTP.activate(user, secret)
    assert secret not in str(Authenticator.objects.get(type="totp").data)
    sign_in(client)
    assert client.get("/compte/").status_code == 302
    client.post("/compte/2fa/authenticate/", {"code": make_totp(secret)})
    assert client.get("/compte/").status_code == 200


def test_account_is_deleted_with_its_data_after_a_new_code(client: Client) -> None:
    make_user()
    sign_in(client)
    assert client.get("/compte/supprimer/").status_code == 200
    page = client.post("/compte/supprimer/")["Location"]
    assert User.objects.exists()
    page = client.post(page, {"recipient": "ada@example.org"})["Location"]
    assert client.post(page, {"code": read_code()})["Location"] == "/"
    assert not User.objects.exists()
    assert not EmailAddress.objects.exists()


def test_google_gives_nothing_but_the_address() -> None:
    account = SocialAccount(provider="google", uid="1", extra_data={"name": "Ada", "picture": "…"})
    login = SocialLogin(user=User(email="ada@example.org"), account=account)
    SocialAccountAdapter().pre_social_login(Mock(), login)
    assert account.extra_data == {}


@pytest.mark.parametrize("path", ["/compte/login/", "/compte/signup/", "/compte/login/code/"])
def test_pages_are_protected_against_foreign_scripts(client: Client, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert "script-src 'self'" in response["Content-Security-Policy"]
    assert response["X-Frame-Options"] == "DENY"


def test_administration_is_closed_to_visitors(client: Client) -> None:
    assert client.get("/gestion/", follow=True).redirect_chain[-1][0].startswith("/compte/login/")
    client.force_login(make_user())
    assert client.get("/gestion/", follow=True).status_code == 403


def test_administration_needs_a_second_factor(client: Client) -> None:
    admin = User.objects.create_superuser("admin@example.org")
    EmailAddress.objects.create(user=admin, email=admin.email, verified=True, primary=True)
    client.force_login(admin)
    assert client.get("/gestion/", follow=True).redirect_chain[-1][0] == "/compte/2fa/"
    TOTP.activate(admin, "JBSWY3DPEHPK3PXP")
    assert get_adapter().is_mfa_enabled(admin)
    assert client.get("/gestion/").status_code == 200
    assert client.get("/gestion/accounts/user/").status_code == 200
    assert client.get("/gestion/accounts/user/add/").status_code == 403


def test_command_opens_the_administration_to_an_account() -> None:
    user = make_user()
    call_command("make_admin", "Ada@example.org")
    user.refresh_from_db()
    assert user.is_staff
    with pytest.raises(CommandError, match="No account"):
        call_command("make_admin", "no@example.org")


def test_connection_to_the_database_is_always_checked() -> None:
    names = ("SECRET_KEY", "FIELD_KEY", "HOSTS", "EMAIL_HOST", "EMAIL_HOST_USER")
    variables = dict.fromkeys((*names, "EMAIL_HOST_PASSWORD", "EMAIL_FROM"), "x")
    variables["DATABASE_URL"] = "postgresql://a:b@host/name?sslmode=require&channel_binding=require"
    command = "from config.settings import *; print(DATABASES['default']['OPTIONS'])"
    result = subprocess.run(
        [sys.executable, "-c", command], env=variables, capture_output=True, text=True, check=True
    )
    options = ast.literal_eval(result.stdout)
    assert options["sslmode"] == "verify-full"
    assert options["channel_binding"] == "require"


def test_server_does_not_start_without_its_secrets() -> None:
    """Outside development, no default value can be used by mistake."""
    command = [sys.executable, "-c", "import config.settings"]
    result = subprocess.run(command, env={}, capture_output=True, text=True, check=False)
    assert "KeyError: 'SECRET_KEY'" in result.stderr


def test_tables_are_closed_to_the_other_roles() -> None:
    """Hosts can offer the tables on the web, to roles that they create."""
    with connection.cursor() as cursor:
        cursor.execute("CREATE ROLE authenticated")
        cursor.execute("GRANT ALL ON ALL TABLES IN SCHEMA public TO authenticated")
        cursor.execute("ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO authenticated")
        call_command("close_database")
        cursor.execute("CREATE TABLE later (id int)")
        for table in ("accounts_user", "later"):
            cursor.execute("SELECT has_table_privilege('authenticated', %s, 'SELECT')", [table])
            assert cursor.fetchone() == (False,), table
