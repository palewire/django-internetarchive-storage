"""A Django storage backend that saves files to the Internet Archive."""

from __future__ import annotations

import io
import logging
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import internetarchive
import requests
from django.conf import settings
from django.core.files.base import ContentFile, File
from django.core.files.storage import Storage

logger = logging.getLogger(__name__)


class InternetArchiveStorage(Storage):
    """A Django storage backend that saves files to Internet Archive items.

    Credentials and default metadata are read from the ``IA_STORAGE_*``
    Django settings. Names are in the form ``<identifier>/<filename>``.
    """

    ACCESS_KEY = getattr(settings, "IA_STORAGE_ACCESS_KEY", None)
    SECRET_KEY = getattr(settings, "IA_STORAGE_SECRET_KEY", None)
    base_url = "https://archive.org/download/"

    def _open(self, name: str, mode: str = "rb") -> File:
        """Download a file from archive.org into memory.

        Args:
            name: The file name in the form ``<identifier>/<filename>``.
            mode: The mode the file is opened in. Ignored.

        Returns:
            A Django File wrapping the downloaded bytes.

        Examples:
            >>> InternetArchiveStorage()._open("my-item/file.txt")  # doctest: +SKIP
        """
        logger.debug("Opening %s", name)
        url = self.url(name)
        r = requests.get(url)  # noqa: S113  # Behavior kept as it was before the upgrade
        return File(io.BytesIO(r.content))

    def save(  # ty: ignore[lost-keyword-for-regular-parameter]
        self,
        identifier: str,
        content: dict[str, Any] | File | ContentFile,
        max_length: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Upload a file to an Internet Archive item.

        Args:
            identifier: The unique identifier of the archive.org item.
            content: A File or ContentFile with a name, or a dict mapping a
                file name to a file object in the style the internetarchive
                library expects.
            max_length: The maximum length of the file name.
            metadata: Item metadata. Values here override the IA_STORAGE_*
                settings. Supported keys are collection, title, mediatype,
                contributor, creator, publisher, date, subject and
                extra_metadata.

        Returns:
            The name saved to the backend, as ``<identifier>/<filename>``.

        Raises:
            ValueError: If the content is not a File, ContentFile or dict.

        Examples:
            >>> storage = InternetArchiveStorage()
            >>> storage.save(
            ...     "my-item", ContentFile(b"hi", name="a.txt")
            ... )  # doctest: +SKIP
            'my-item/a.txt'
        """
        metadata = metadata or {}
        # Parse the file out of the content input
        if isinstance(content, dict):
            filename, fileobj = next(iter(content.items()))
            files = {filename: fileobj}
        elif isinstance(content, (File, ContentFile)):
            filename = Path(content.name).name  # ty: ignore[invalid-argument-type]
            files = {filename: content.file}
        else:
            raise ValueError(
                "Inputs must be File or ContentFile objects, or a file dict in the style requested by IA"
            )

        name = self.get_available_name(identifier, filename, max_length=max_length)

        # Set the metadata what will be uploaded
        clean_metadata = {}
        if metadata.get("collection") or getattr(
            settings, "IA_STORAGE_COLLECTION", None
        ):
            clean_metadata["collection"] = metadata.get("collection") or getattr(
                settings, "IA_STORAGE_COLLECTION", None
            )

        if metadata.get("title") or getattr(settings, "IA_STORAGE_TITLE", None):
            clean_metadata["title"] = metadata.get("title") or getattr(
                settings, "IA_STORAGE_TITLE", None
            )

        if metadata.get("mediatype") or getattr(settings, "IA_STORAGE_MEDIATYPE", None):
            clean_metadata["mediatype"] = metadata.get("mediatype") or getattr(
                settings, "IA_STORAGE_MEDIATYPE", None
            )

        if metadata.get("contributor") or getattr(
            settings, "IA_STORAGE_CONTRIBUTOR", None
        ):
            clean_metadata["contributor"] = metadata.get("contributor") or getattr(
                settings, "IA_STORAGE_CONTRIBUTOR", None
            )

        if metadata.get("creator") or getattr(settings, "IA_STORAGE_CREATOR", None):
            clean_metadata["creator"] = metadata.get("creator") or getattr(
                settings, "IA_STORAGE_CREATOR", None
            )

        if metadata.get("publisher") or getattr(settings, "IA_STORAGE_PUBLISHER", None):
            clean_metadata["publisher"] = metadata.get("publisher") or getattr(
                settings, "IA_STORAGE_PUBLISHER", None
            )

        if metadata.get("date") or getattr(settings, "IA_STORAGE_DATE", None):
            clean_metadata["date"] = metadata.get("date") or getattr(
                settings, "IA_STORAGE_DATE", None
            )

        if metadata.get("subject") or getattr(settings, "IA_STORAGE_SUBJECT", None):
            clean_metadata["subject"] = metadata.get("subject") or getattr(
                settings, "IA_STORAGE_SUBJECT", None
            )

        if metadata.get("extra_metadata") or getattr(
            settings, "IA_STORAGE_EXTRA_METADATA", {}
        ):
            e = metadata.get("extra_metadata") or getattr(
                settings, "IA_STORAGE_EXTRA_METADATA", {}
            )
            clean_metadata.update(**e)

        # Prep the upload
        kwargs: dict[str, Any] = dict(files=files, metadata=clean_metadata)  # noqa: C408

        if self.ACCESS_KEY and self.SECRET_KEY:
            kwargs["access_key"] = self.ACCESS_KEY
            kwargs["secret_key"] = self.SECRET_KEY

        # Log some debugging stuff
        logger.debug("Uploading item to archive.org")
        logger.debug("identifier: %s", identifier)
        logger.debug("name: %s", name)
        logger.debug("content: %s", files)
        logger.debug("metadata: %s", clean_metadata)

        # Do the upload
        item = internetarchive.upload(identifier, **kwargs)
        logger.debug(item)

        # Return the name saved to the backend
        return name

    def get_available_name(  # ty: ignore[incompatible-method-override]
        self, identifier: str, filename: str, max_length: int | None = None
    ) -> str:
        """Return a name that is free on the target storage system.

        Args:
            identifier: The unique identifier of the archive.org item.
            filename: The name of the file inside the item.
            max_length: The maximum length of the name. Ignored.

        Returns:
            The name in the form ``<identifier>/<filename>``.

        Raises:
            FileExistsError: If the file already exists in the item.

        Examples:
            >>> InternetArchiveStorage().get_available_name(
            ...     "item", "a.txt"
            ... )  # doctest: +SKIP
            'item/a.txt'
        """
        # Merge the identifier and filename together
        path = f"{identifier}/{filename}"
        # Figure out if the name already exists on Internet Archive
        exists = self.exists(identifier, filename)
        if exists:
            raise FileExistsError(
                f"File name of {filename} already exists in identifier {identifier}"
            )
        # Assuming we are okay, return the path
        return path

    def url(self, name: str) -> str:
        """Return the public download URL for a file.

        Args:
            name: The file name in the form ``<identifier>/<filename>``.

        Returns:
            The archive.org download URL.

        Examples:
            >>> InternetArchiveStorage().url("item/a.txt")
            'https://archive.org/download/item/a.txt'
        """
        return urljoin(self.base_url, name)

    def size(self, name: str) -> int | None:
        """Return the size in bytes of a file, as reported by archive.org.

        Args:
            name: The file name in the form ``<identifier>/<filename>``.

        Returns:
            The length reported by the server.

        Examples:
            >>> InternetArchiveStorage().size("item/a.txt")  # doctest: +SKIP
            30
        """
        url = self.url(name)
        r = urllib.request.urlopen(url)  # noqa: S310  # The base URL is https
        return r.length

    def exists(  # ty: ignore[incompatible-method-override]
        self, identifier: str, filename: str
    ) -> bool:
        """Check whether a file exists in an archive.org item.

        Args:
            identifier: The unique identifier of the archive.org item.
            filename: The name of the file inside the item.

        Returns:
            True if the file is found.

        Examples:
            >>> InternetArchiveStorage().exists("item", "a.txt")  # doctest: +SKIP
            False
        """
        # Query the file list from the API
        logger.debug("Seeing if %s/%s exists", identifier, filename)
        results = list(
            internetarchive.get_files(identifier, filename)  # ty: ignore[invalid-argument-type]
        )
        logger.debug("results: %s", results)
        return len(results) > 0

    def delete(  # ty: ignore[incompatible-method-override]
        self, identifier: str, filename: str
    ) -> None:
        """Delete a file from an archive.org item.

        Args:
            identifier: The unique identifier of the archive.org item.
            filename: The name of the file inside the item.

        Examples:
            >>> InternetArchiveStorage().delete("item", "a.txt")  # doctest: +SKIP
        """
        kwargs: dict[str, Any] = {}
        if self.ACCESS_KEY and self.SECRET_KEY:
            kwargs["access_key"] = self.ACCESS_KEY
            kwargs["secret_key"] = self.SECRET_KEY
        logger.debug("Deleting %s/%s", identifier, filename)
        internetarchive.delete(identifier, filename, **kwargs)  # ty: ignore[invalid-argument-type]
