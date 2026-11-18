"""Read-only product master for the New Application form."""
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pymongo import ASCENDING
from pymongo.collection import Collection

from app.config import settings
from app.db import get_db
from app.models.product import Product, ProductSummary
from app.security import get_current_user

router = APIRouter(prefix="/api/products", tags=["products"], dependencies=[Depends(get_current_user)])


def _products() -> Collection:
    return get_db()[settings.products_collection]


def to_product(doc: dict[str, Any]) -> Product:
    data = {k: v for k, v in doc.items() if k not in ("_id", "applicant_fields")}  # applicant fields are shared
    return Product(code=doc["_id"], **data)


@router.get("", response_model=list[ProductSummary])
def list_products() -> list[ProductSummary]:
    """Active products for the picker, in display order."""
    docs = _products().find(
        {"active": True}, {"name": 1, "description": 1, "loan_fields.key": 1, "documents.key": 1}
    ).sort([("order", ASCENDING), ("name", ASCENDING)])
    return [
        ProductSummary(
            code=d["_id"],
            name=d["name"],
            description=d.get("description"),
            loan_field_count=len(d.get("loan_fields", [])),
            document_count=len(d.get("documents", [])),
        )
        for d in docs
    ]


# exclude_none: documents only carry the settings that apply to their type.
@router.get("/{code}", response_model=Product, response_model_exclude_none=True)
def get_product(code: str) -> Product:
    """One product with its loan fields and the documents to collect for it."""
    doc = _products().find_one({"_id": code, "active": True})
    if not doc:
        raise HTTPException(404, "Product not found.")
    return to_product(doc)
