"""Common pagination and message response schemas."""

from typing import Generic, List, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated response wrapper."""

    items: List[T]
    total: int
    page: int
    page_size: int


class MessageResponse(BaseModel):
    """Simple confirmation response."""

    message: str
