"""Dependencies: small functions FastAPI runs before a route. Tests swap them out with
`app.dependency_overrides`, which is how we test without the real RAG or LLM."""

import os
import secrets

from fastapi import Header, HTTPException, Request, status


def get_rag(request: Request):
    return request.app.state.rag


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("SERVICE_API_KEY")
    if not expected:
        # Fail closed: a missing server key must not mean "no auth".
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "SERVICE_API_KEY not set on the server")
    # compare_digest takes the same time whether the first or last character differs (no timing leak)
    if x_api_key is None or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing or invalid X-API-Key header")
