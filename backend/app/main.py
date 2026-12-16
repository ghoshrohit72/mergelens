from contextlib import asynccontextmanager
from pathlib import Path
import os
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .demo import SCENARIOS, scenario
from .engine import evaluate
from .models import EvaluationRequest
from .store import PassportStore
from .gitlab import import_project
from .github import GitHubImportError, import_repository

def create_app(database_url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.store = PassportStore(database_url or os.getenv("DATABASE_URL","sqlite:///./mergelens.db"))
        yield
        app.state.store.engine.dispose()

    app = FastAPI(title="MergeLens", version="0.1.0", lifespan=lifespan)

    @app.get("/api/health")
    def health():
        return {"status":"ok", "version":"0.1.0"}

    @app.get("/api/scenarios")
    def scenarios():
        return SCENARIOS

    @app.get("/api/scenarios/{name}")
    def demo(name: str):
        if name not in SCENARIOS:
            raise HTTPException(404, "Scenario not found")
        bundle = scenario(name)
        return {"bundle": bundle.model_dump(mode="json"), "passport": evaluate(bundle)}

    @app.post("/api/evaluate")
    def run(bundle: EvaluationRequest, request: Request):
        passport = evaluate(bundle)
        key = request.app.state.store.save(passport)
        return {"id": key, "passport": passport}

    @app.get("/api/history")
    def history(request: Request):
        return request.app.state.store.recent()

    @app.get("/api/history/{key}")
    def get_history(key: str, request: Request):
        passport = request.app.state.store.get(key)
        if passport is None:
            raise HTTPException(404, "Evaluation not found")
        return passport

    @app.get("/api/meta")
    def meta():
        return {
            "gitlab_import_enabled": os.getenv("ENABLE_GITLAB_IMPORT","false").lower() == "true",
            "github_import_enabled": os.getenv("ENABLE_GITHUB_IMPORT","false").lower() == "true",
        }

    class ImportRequest(BaseModel):
        project: str = Field(min_length=1, max_length=255)
        branch: str = Field(default="main", min_length=1, max_length=255)

    @app.post("/api/import/gitlab")
    def sync(data: ImportRequest):
        if os.getenv("ENABLE_GITLAB_IMPORT","false").lower() != "true":
            raise HTTPException(403, "GitLab import is disabled for this instance")
        try:
            bundle = import_project(data.project, data.branch)
            return {"bundle": bundle.model_dump(mode="json"), "passport": evaluate(bundle)}
        except ValueError as error:
            raise HTTPException(400, str(error)) from None
        except (httpx.HTTPError, KeyError, TypeError):
            raise HTTPException(502, "GitLab import failed. Check project, branch, access and connectivity.") from None

    class GitHubImportRequest(ImportRequest):
        workflow: str = Field(default="ci.yml", min_length=1, max_length=100)

    @app.post("/api/import/github")
    def sync_github(data: GitHubImportRequest):
        if os.getenv("ENABLE_GITHUB_IMPORT", "false").lower() != "true":
            raise HTTPException(403, "GitHub import is disabled for this instance")
        try:
            bundle = import_repository(data.project, data.branch, data.workflow)
            return {"bundle": bundle.model_dump(mode="json"), "passport": evaluate(bundle)}
        except GitHubImportError as error:
            raise HTTPException(error.status_code, str(error)) from None
        except ValueError as error:
            raise HTTPException(400, str(error)) from None

    assets = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if assets.exists():
        app.mount("/", StaticFiles(directory=assets, html=True), name="frontend")
    return app

app = create_app()
