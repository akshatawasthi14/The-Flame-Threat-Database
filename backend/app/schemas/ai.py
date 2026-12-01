from datetime import datetime

from pydantic import Field, model_validator

from app.schemas.common import RequestModel, ResponseModel, Text


class QueryRequest(RequestModel):
    question: Text = Field(min_length=3, max_length=500)
    date_from: datetime | None = None
    date_to: datetime | None = None
    location: Text | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def dates(self):
        for value in (self.date_from, self.date_to):
            if value is not None and value.tzinfo is None:
                raise ValueError("dates must include a timezone")
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be before date_to")
        return self


class Citation(ResponseModel):
    report_id: str
    snippet: str


class QueryResponse(ResponseModel):
    answer: str
    citations: list[Citation]
    evidence_strength: str | None
    uncertainty: str
    route: str


class SimilarItem(ResponseModel):
    report_id: int
    incident_id: int | None
    villain_id: int | None
    cosine_similarity: float


class SuggestedLink(ResponseModel):
    villain_id: int
    status: str
    evidence: list[int]


class AssessmentResult(ResponseModel):
    id: int
    suggested_threat_level: str
    model_confidence: float
    review_required: bool
    reason: str


class AnalyzeResponse(ResponseModel):
    incident_id: int
    similar: list[SimilarItem]
    suggested_links: list[SuggestedLink]
    assessment: AssessmentResult
    uncertainty: str
