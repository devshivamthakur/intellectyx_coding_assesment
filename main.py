import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import AzureChatOpenAI
from pydantic import BaseModel, Field

load_dotenv()

app = FastAPI(
    title="AI Summary and Sentiment/Emoji Translator API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    user_input: str = Field(
        ...,
        min_length=5,
        description="Raw user content (up to a few pages of text).",
    )


class AnalyzeResponse(BaseModel):
    summary_lines: list[str] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Exactly four concise summary lines.",
    )
    sentiment: str = Field(
        ...,
        description="Overall sentiment label: positive, neutral, or negative.",
    )
    highlights: list[dict[str, str]] = Field(
        ...,
        min_length=1,
        description=(
            "Key sentences that influenced sentiment with emoji and reason. "
            "Each item has sentence, emoji, and reason."
        ),
    )


def get_llm() -> AzureChatOpenAI:
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")

    if not api_key or not endpoint or not deployment:
        raise HTTPException(
            status_code=500,
            detail=(
                "Missing Azure OpenAI environment variables. "
                "Set AZURE_OPENAI_API_KEY, AZURE_OPENAI_ENDPOINT, and "
                "AZURE_OPENAI_DEPLOYMENT_NAME."
            ),
        )

    return AzureChatOpenAI(
        deployment_name=deployment,
        model_name=deployment,
        azure_endpoint=endpoint,
        openai_api_version=api_version,
        openai_api_key=api_key,
        temperature=0.2,
    )


SYSTEM_PROMPT = """
You are an analyzer that returns STRICT JSON only.

Task:
Given the user's input text, produce:
1) summary_lines: exactly 4 concise lines that summarize the full input.
2) sentiment: one of "positive", "neutral", or "negative".
3) highlights: key input sentences that justify the sentiment.
   Each highlight item must include:
   - sentence: exact or near-exact sentence from user input
   - emoji: one relevant emoji
   - reason: short explanation for why this sentence supports the sentiment

Rules:
- Return valid JSON only. No markdown fences, no extra text.
- Keep outputs concise and factual.
- Preserve user intent and avoid hallucinating details.
- Output schema must be exactly:
  {
    "summary_lines": ["...", "...", "...", "..."],
    "sentiment": "positive|neutral|negative",
    "highlights": [
      {"sentence":"...", "emoji":"...", "reason":"..."}
    ]
  }
"""


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/v1/analyze", response_model=AnalyzeResponse)
def analyze_text(payload: AnalyzeRequest) -> AnalyzeResponse:
    llm = get_llm()
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=payload.user_input),
    ]

    try:
        llm_response = llm.invoke(messages)
        data = json.loads(llm_response.content)
        summary_lines = data.get("summary_lines", [])
        sentiment = str(data.get("sentiment", "")).strip().lower()
        highlights = data.get("highlights", [])

        if not isinstance(summary_lines, list) or len(summary_lines) != 4:
            raise HTTPException(
                status_code=502,
                detail="Model must return exactly 4 summary lines.",
            )

        cleaned_summary = [str(line).strip() for line in summary_lines]
        if any(not line for line in cleaned_summary):
            raise HTTPException(status_code=502, detail="Summary lines cannot be empty.")

        if sentiment not in {"positive", "neutral", "negative"}:
            raise HTTPException(
                status_code=502,
                detail="Model must return sentiment as positive, neutral, or negative.",
            )

        if not isinstance(highlights, list) or len(highlights) == 0:
            raise HTTPException(
                status_code=502,
                detail="Model must return at least one highlight.",
            )

        cleaned_highlights = []
        for item in highlights:
            if not isinstance(item, dict):
                continue
            sentence = str(item.get("sentence", "")).strip()
            emoji = str(item.get("emoji", "")).strip()
            reason = str(item.get("reason", "")).strip()
            if sentence and emoji and reason:
                cleaned_highlights.append(
                    {"sentence": sentence, "emoji": emoji, "reason": reason}
                )

        if not cleaned_highlights:
            raise HTTPException(
                status_code=502,
                detail="Model highlights are invalid or empty.",
            )

        return AnalyzeResponse(
            summary_lines=cleaned_summary,
            sentiment=sentiment,
            highlights=cleaned_highlights,
        )
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=502,
            detail="Model returned non-JSON output. Please retry.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to analyze input: {str(exc)}",
        ) from exc
