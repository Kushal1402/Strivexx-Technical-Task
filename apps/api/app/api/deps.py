"""Shared route dependencies."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.session import get_db

# Routes declare `db: DbSession` and hand it to a service; they never query it themselves.
DbSession = Annotated[Session, Depends(get_db)]
