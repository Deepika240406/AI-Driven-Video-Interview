from pydantic import BaseModel


class Message(BaseModel):
    message: str


class Paginated(BaseModel):
    items: list
    total: int
