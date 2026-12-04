from pydantic import BaseModel

from app.schemas.user import UserOut


class UserPageOut(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int
