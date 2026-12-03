"""PayNova backend entrypoint — modular monolith."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agents.transaction_agent import TransactionAgent
from app.api.router import api_router
from app.core.config import settings
from app.data.seed import seed_transactions
from app.integrations.llm import OpenAILLMClient
from app.orchestrator.orchestrator import Orchestrator
from app.services.chat_service import ChatService


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_transactions(reset=True)

    llm = OpenAILLMClient()
    orchestrator = Orchestrator(llm=llm)
    transaction_agent = TransactionAgent(llm=llm)
    orchestrator.register(
        transaction_agent,
        description="Transaction history, search, spend analytics, comparisons, status",
    )

    app.state.orchestrator = orchestrator
    app.state.chat_service = ChatService(orchestrator)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered payment assistant API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


def run() -> None:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )


if __name__ == "__main__":
    run()
