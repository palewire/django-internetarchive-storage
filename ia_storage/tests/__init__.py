"""Offline tests. Every call to the Internet Archive is replaced by a mock."""

import io
from pathlib import Path
from unittest import mock

from django.core.files.base import ContentFile, File
from django.db import models
from django.test import TestCase

from ia_storage.fields import InternetArchiveFileField
from ia_storage.storage import InternetArchiveStorage

IDENTIFIER = "test-item"
NAME = "text.txt"
PATH = f"{IDENTIFIER}/{NAME}"
URL = f"https://archive.org/download/{PATH}"


class TestModel(models.Model):
    data = InternetArchiveFileField()


class StorageTests(TestCase):
    def setUp(self):
        self.storage = InternetArchiveStorage()
        self.this_dir = Path(__file__).parent

    def test_url(self):
        assert self.storage.url(PATH) == URL

    def test_exists(self):
        with mock.patch("internetarchive.get_files", return_value=iter([object()])):
            assert self.storage.exists(IDENTIFIER, NAME)
        with mock.patch("internetarchive.get_files", return_value=iter([])):
            assert not self.storage.exists(IDENTIFIER, NAME)

    def test_get_available_name(self):
        with mock.patch("internetarchive.get_files", return_value=iter([])):
            assert self.storage.get_available_name(IDENTIFIER, NAME) == PATH
        with mock.patch("internetarchive.get_files", return_value=iter([object()])):
            with self.assertRaises(FileExistsError):
                self.storage.get_available_name(IDENTIFIER, NAME)

    def test_save_contentfile(self):
        with (
            mock.patch("internetarchive.get_files", return_value=iter([])),
            mock.patch("internetarchive.upload") as upload,
        ):
            name = self.storage.save(
                IDENTIFIER,
                ContentFile(b"hello", name=NAME),
                metadata={"title": "A title", "extra_metadata": {"foo": "bar"}},
            )
        assert name == PATH
        args, kwargs = upload.call_args
        assert args == (IDENTIFIER,)
        assert list(kwargs["files"]) == [NAME]
        assert kwargs["access_key"] == "fake-access-key"
        assert kwargs["secret_key"] == "fake-secret-key"  # pragma: allowlist secret
        # Passed-in metadata wins, and settings fill in the rest
        assert kwargs["metadata"] == {
            "collection": "test_collection",
            "title": "A title",
            "mediatype": "data",
            "contributor": "palewire",
            "creator": "palewire",
            "publisher": "palewire/django-internetarchive-storage",
            "subject": ["test"],
            "foo": "bar",
        }

    def test_save_file(self):
        with (
            mock.patch("internetarchive.get_files", return_value=iter([])),
            mock.patch("internetarchive.upload") as upload,
            (self.this_dir / NAME).open() as f,
        ):
            name = self.storage.save(IDENTIFIER, File(f))
        assert name == PATH
        assert list(upload.call_args.kwargs["files"]) == [NAME]

    def test_save_dict(self):
        fileobj = io.StringIO("content")
        with (
            mock.patch("internetarchive.get_files", return_value=iter([])),
            mock.patch("internetarchive.upload") as upload,
        ):
            name = self.storage.save(IDENTIFIER, {NAME: fileobj})
        assert name == PATH
        assert upload.call_args.kwargs["files"] == {NAME: fileobj}

    def test_save_bad_input(self):
        with self.assertRaises(ValueError):
            self.storage.save(IDENTIFIER, "not a file")  # ty: ignore[invalid-argument-type]

    def test_save_existing_file_raises(self):
        with (
            mock.patch("internetarchive.get_files", return_value=iter([object()])),
            mock.patch("internetarchive.upload") as upload,
        ):
            with self.assertRaises(FileExistsError):
                self.storage.save(IDENTIFIER, ContentFile(b"hello", name=NAME))
        upload.assert_not_called()

    def test_open(self):
        response = mock.Mock(content=b"hello")
        with mock.patch("requests.get", return_value=response) as get:
            f = self.storage.open(PATH)
            assert f.read() == b"hello"
        get.assert_called_once_with(URL)

    def test_size(self):
        with mock.patch("urllib.request.urlopen", return_value=mock.Mock(length=30)):
            assert self.storage.size(PATH) == 30

    def test_delete(self):
        with mock.patch("internetarchive.delete") as delete:
            self.storage.delete(IDENTIFIER, NAME)
        delete.assert_called_once_with(
            IDENTIFIER,
            NAME,
            access_key="fake-access-key",
            secret_key="fake-secret-key",  # noqa: S106  # pragma: allowlist secret
        )


class FieldTests(TestCase):
    def test_save_and_delete(self):
        obj = TestModel.objects.create()  # ty: ignore[missing-attribute]
        with (
            mock.patch("internetarchive.get_files", return_value=iter([])),
            mock.patch("internetarchive.upload") as upload,
        ):
            obj.data.save(
                IDENTIFIER, ContentFile(b"hello", name=NAME), metadata={"title": "T"}
            )
        upload.assert_called_once()
        assert obj.data.name == PATH
        assert obj.data.url == URL
        obj.refresh_from_db()
        assert obj.data.name == PATH

        with mock.patch("internetarchive.delete") as delete:
            obj.data.delete()
        delete.assert_called_once()
        obj.refresh_from_db()
        assert not obj.data

    def test_delete_empty_does_nothing(self):
        obj = TestModel.objects.create()  # ty: ignore[missing-attribute]
        with mock.patch("internetarchive.delete") as delete:
            obj.data.delete()
        delete.assert_not_called()
