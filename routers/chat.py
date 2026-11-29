from fastapi import APIRouter, HTTPException
from requests.exceptions import RequestException

from models.schemas import ChatResponse, QueryRequest
from services.generation import answer_question
from services.retrieval import retrieve
from services.transcript import extract_video_id

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(request: QueryRequest):
    try:
        if request.doc_id:
            source_id, timestamped = request.doc_id, False
        else:
            source_id, timestamped = extract_video_id(request.url), True
        data = retrieve(source_id, request.question)
        res = answer_question(request.question, data, timestamped)
        return ChatResponse(answer=res, citations=data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    except RequestException as exc:
        raise HTTPException(403, detail=str(exc))  
