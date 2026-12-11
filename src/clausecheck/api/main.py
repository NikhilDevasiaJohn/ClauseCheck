from fastapi import FastAPI

from clausecheck import __version__

app = FastAPI(title="ClauseCheck", version=__version__)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}
