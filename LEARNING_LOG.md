# Learning log

- M0 — Verify what you install. Check the local version with `pip show`, verify the publisher on PyPI, and read the caller's source at the installed version. Starlette 1.10.0 prefers `httpx2` in `TestClient`, and PyPI identifies `pydantic/httpx2` as the publisher of the 2.16.2 wheel. [Starlette source](https://github.com/Kludex/starlette/blob/1.10.0/starlette/testclient.py#L27-L44) · [PyPI wheel provenance](https://pypi.org/project/httpx2/2.16.2/#httpx2-2.16.2-py3-none-any.whl)
