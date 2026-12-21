"""Request/response models. FastAPI validates requests against these and builds /docs from them."""

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000, examples=["drip pump says blocked but tubing is fine"])


class Source(BaseModel):
    n: int = Field(description="Citation number used in the answer, e.g. [1]")
    manual: str
    page: int
    section: str


class AskResponse(BaseModel):
    status: str = Field(description="answered | refused_weak_evidence | blocked_injection | refused_by_model | "
                                    "failed_citation_check | retrieval_only")
    answer: str
    sources: list[Source] = []
    pii_masked: list[str] = []


class HealthResponse(BaseModel):
    status: str
    chunks: int
    llm_configured: bool
