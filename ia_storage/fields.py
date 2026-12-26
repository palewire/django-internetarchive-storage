"""A Django file field that stores its files on the Internet Archive."""

from __future__ import annotations

from typing import Any

from django.db.models.fields.files import FieldFile, FileField

from ia_storage.storage import InternetArchiveStorage


class InternetArchiveFieldFile(FieldFile):
    """A field file that saves to and deletes from archive.org items."""

    def save(  # type: ignore[override]
        self,
        name: str,
        content: Any,  # noqa: ANN401
        save: bool = True,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Upload content to the Internet Archive and update the model.

        Args:
            name: The unique identifier of the archive.org item.
            content: A File, ContentFile or file dict to upload.
            save: Whether to save the model instance afterward.
            metadata: Item metadata that overrides the IA_STORAGE_* settings.

        Examples:
            >>> obj.data.save(
            ...     "my-item", ContentFile(b"hi", name="a.txt")
            ... )  # doctest: +SKIP
        """
        name = self.field.generate_filename(self.instance, name)
        self.name = self.storage.save(
            name, content, max_length=self.field.max_length, metadata=metadata or {}
        )
        setattr(self.instance, self.field.attname, self.name)
        self._committed = True

        # Save the object because it has changed, unless save is False
        if save:
            self.instance.save()

    def delete(self, save: bool = True) -> None:
        """Delete the file from the Internet Archive and clear the field.

        Args:
            save: Whether to save the model instance afterward.

        Examples:
            >>> obj.data.delete()  # doctest: +SKIP
        """
        if not self:
            return

        identifier, filename = self.name.split("/")  # ty: ignore[missing-union-attribute]
        self.storage.delete(identifier, filename)

        self.name = None
        setattr(self.instance, self.field.attname, self.name)
        self._committed = False

        if save:
            self.instance.save()


class InternetArchiveFileField(FileField):
    """A FileField that uses InternetArchiveStorage by default."""

    attr_class = InternetArchiveFieldFile

    def __init__(
        self,
        verbose_name: str | None = None,
        name: str | None = None,
        upload_to: Any = "",  # noqa: ANN401
        storage: Any = InternetArchiveStorage,  # noqa: ANN401
        **kwargs: Any,  # noqa: ANN401
    ) -> None:
        """Set up the field with the Internet Archive storage.

        Args:
            verbose_name: A human-readable name for the field.
            name: The field name.
            upload_to: Passed to Django's FileField.
            storage: A storage class or instance. Defaults to InternetArchiveStorage.
            **kwargs: Passed on to Django's FileField.

        Examples:
            >>> InternetArchiveFileField()  # doctest: +SKIP
        """
        super().__init__(
            verbose_name=verbose_name,
            name=name,
            upload_to=upload_to,
            storage=storage,
            **kwargs,
        )
