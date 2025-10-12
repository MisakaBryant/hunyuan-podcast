from datetime import datetime

from pydantic import BaseModel

from dto.prompt import Prompt


class TaskDTO(BaseModel):
    id: str
    done: bool
    prompt: Prompt | None
    text: str | None
    speech: str | None
    created_at: datetime

    class Config:
        orm_mode = True
