"""CSV onboarding endpoints."""

from fastapi import APIRouter, UploadFile, File

router = APIRouter()


@router.post("/onboard/csv/providers")
async def upload_providers_csv(file: UploadFile = File(...)):
    """Upload providers CSV for tenant onboarding."""
    return {"status": "processing", "filename": file.filename}


@router.post("/onboard/csv/departments")
async def upload_departments_csv(file: UploadFile = File(...)):
    """Upload departments CSV."""
    return {"status": "processing", "filename": file.filename}


@router.post("/onboard/csv/knowledge")
async def upload_knowledge_csv(file: UploadFile = File(...)):
    """Upload knowledge base CSV (FAQs, hours, etc)."""
    return {"status": "processing", "filename": file.filename}


@router.get("/onboard/status/{tenant_id}")
async def get_onboard_status(tenant_id: str):
    """Get onboarding status for a tenant."""
    return {"status": "pending", "tenant_id": tenant_id}
