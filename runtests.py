"""Run the test suite with a minimal, offline Django configuration."""

import django
from django.conf import settings
from django.core.management import call_command


def main() -> None:
    """Configure Django with fake credentials and run the tests.

    The credentials are made up. The tests replace every call to the
    Internet Archive with a mock, so nothing leaves the machine.

    Examples:
        >>> main()  # doctest: +SKIP
    """
    settings.configure(
        IA_STORAGE_ACCESS_KEY="fake-access-key",
        IA_STORAGE_SECRET_KEY="fake-secret-key",  # noqa: S106  # pragma: allowlist secret
        IA_STORAGE_COLLECTION="test_collection",
        IA_STORAGE_CONTRIBUTOR="palewire",
        IA_STORAGE_CREATOR="palewire",
        IA_STORAGE_PUBLISHER="palewire/django-internetarchive-storage",
        IA_STORAGE_MEDIATYPE="data",
        IA_STORAGE_SUBJECT=["test"],
        DATABASES={
            "default": {"NAME": ":memory:", "ENGINE": "django.db.backends.sqlite3"}
        },
        INSTALLED_APPS=("ia_storage",),
        DEFAULT_AUTO_FIELD="django.db.models.BigAutoField",
    )
    django.setup()
    call_command("test", "ia_storage")


if __name__ == "__main__":
    main()
