from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from ..database import get_db
from .. import models, schemas

from ..utils import product_search_rapidapi_example as product_search

router = APIRouter(prefix="/suggestions", tags=["Product Suggestions"])



@router.get("/", response_model=List[schemas.ProductSuggestionOut])
def get_product_suggestions(
    product_name: str = Query(..., description="Name of the product to search for"),
    budget: float = Query(..., description="Maximum budget for the product"),
    db: Session = Depends(get_db)
):
    # Fetch suggestions from real product search utility
    suggestions = product_search.search_products(product_name, budget)
    return suggestions
