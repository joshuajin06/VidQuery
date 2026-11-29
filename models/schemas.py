from pydantic import BaseModel, Field, model_validator

from services.jobs import JobStatus


class SummarizeRequest(BaseModel):
    url: str


class SummarizeTextRequest(BaseModel):
    transcript: str = Field(min_length=1)


class IndexRequest(BaseModel):
    url: str


class IndexTextResponse(BaseModel):
    job_id: str
    doc_id: str


class QueryRequest(BaseModel):
    url: str | None = None
    doc_id: str | None = None
    question: str = Field(min_length=1)

    @model_validator(mode="after")
    def one_source(self):
        if (self.url is None) == (self.doc_id is None):
            raise ValueError("Provide exactly one of url or doc_id")
        return self


class RetrievedChunk(BaseModel):
    text: str
    start: float
    end: float
    distance: float


class QueryResponse(BaseModel):
    chunks: list[RetrievedChunk]


class ChatResponse(BaseModel):
    answer: str
    citations: list[RetrievedChunk]


class JobCreatedResponse(BaseModel):
    job_id: str


class JobStatusResponse(BaseModel):
    status: JobStatus
    progress_current: int | None = None
    progress_total: int | None = None
    summary: str | None = None
    error: str | None = None
