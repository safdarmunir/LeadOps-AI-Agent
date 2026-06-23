from fastapi import FastAPI

from app.api.middleware import CorrelationIdMiddleware
from app.api.routes.agent import router as agent_router
from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.knowledge import router as knowledge_router
from app.api.routes.leads import router as leads_router
from app.api.routes.outreach import router as outreach_router
from app.api.routes.users import router as users_router
from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging(get_settings().log_level)
app = FastAPI(
    title="LeadOps AI Agent API",
    version="0.1.0",
    description="Controlled lead operations API. Phase 1 exposes lead management only.",
)
app.add_middleware(CorrelationIdMiddleware)
app.include_router(health_router)
app.include_router(audit_router)
app.include_router(auth_router)
app.include_router(agent_router)
app.include_router(leads_router)
app.include_router(knowledge_router)
app.include_router(outreach_router)
app.include_router(users_router)
