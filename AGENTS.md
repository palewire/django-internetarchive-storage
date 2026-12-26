# Agent Guide

This repository is `django-internetarchive-storage`, a small Django package
published on PyPI. It provides a storage backend and a file field that save
files to Internet Archive items. The import name is `ia_storage`.

## Repository Structure

- `ia_storage/storage.py`: `InternetArchiveStorage`, the storage backend.
- `ia_storage/fields.py`: `InternetArchiveFileField` and its field file.
- `ia_storage/tests/`: Tests. Every call to the Internet Archive is mocked.
- `runtests.py`: Configures Django with fake settings and runs the tests.
- `example/`: A sample Django project. It is not packaged or linted.
- `docs/`: Sphinx documentation, built by the Documentation workflow.
- `.github/workflows/continuous-deployment.yml`: Checks, tests, build and
  the tagged PyPI release.
- `Makefile`: Setup and check commands.

## Setup

- Use `uv` for everything. Run `make install` to set up the project.
- Run `make check` before you commit. It runs lint, a format check and the
  `ty` type checker.
- Run `make test` for the tests. Run them on Python 3.12 and 3.13 when you
  change behavior.
- The pre-commit hooks also run on commit. Install them with `make install`.

## Rules

- This is a published package. Do not change the public names
  (`InternetArchiveStorage`, `InternetArchiveFileField`), the
  `IA_STORAGE_*` settings, or how the version is set (it comes from git tags
  through `setuptools_scm`) unless the task asks.
- Never upload anything to the Internet Archive from tests or scripts. Mock
  `internetarchive` and `requests`. Never use real credentials.
- Never publish a release or push a tag unless Ben asks.
- Never read, print or commit `.env` files or tokens.
- Write Google-style docstrings for every function, with Args, Returns and
  Examples. Use `# doctest: +SKIP` on examples that would call the network.
- Use type hints in the short form (`list`, `X | None`).
- Prefer a per-line `# noqa: RULE  # reason` over a risky rewrite.
