# coffee-ai-pii-storage/app/main.py

from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import BaseModel
from typing import Dict, Any
import logging

from app.config import settings
from app.services.pii_storage_service import pii_storage_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="PII Storage Service", version="1.0.0", docs_url=None, redoc_url=None)

async def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != settings.API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return x_api_key

class StorePIIRequest(BaseModel):
    tenant_id: str
    customer_id: str
    pii_data: Dict[str, Any]

class RetrievePIIRequest(BaseModel):
    tenant_id: str
    customer_id: str

class DeletePIIRequest(BaseModel):
    tenant_id: str
    customer_id: str
    reason: str

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "pii-storage",
        "data_location": "RU (Selectel)",
        "encryption": "AES-256-GCM"
    }

@app.post("/api/pii/store")
async def store_pii(request: StorePIIRequest, api_key: str = Depends(verify_api_key)):
    try:
        await pii_storage_service.store_customer_pii(
            request.tenant_id, request.customer_id, request.pii_data
        )
        return {"success": True}
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/pii/retrieve")
async def retrieve_pii(request: RetrievePIIRequest, api_key: str = Depends(verify_api_key)):
    try:
        pii_data = await pii_storage_service.retrieve_customer_pii(
            request.tenant_id, request.customer_id
        )
        if not pii_data:
            raise HTTPException(status_code=404, detail="PII not found")
        return {"success": True, "pii_data": pii_data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/pii/delete")
async def delete_pii(request: DeletePIIRequest, api_key: str = Depends(verify_api_key)):
    try:
        await pii_storage_service.delete_customer_pii(
            request.tenant_id, request.customer_id, request.reason
        )
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.on_event("startup")
async def startup():
    logger.info("🚀 PII Storage Service (Selectel, РФ) запускается...")
    await pii_storage_service.initialize()
    logger.info("✅ Готов")
