from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import router
from .database import Base, engine, migrate_schema, repair_legacy_transaction_signs
from . import models  # noqa: F401

Base.metadata.create_all(bind=engine)
migrate_schema()
repair_legacy_transaction_signs()
app = FastAPI(title="Ledgerly API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
