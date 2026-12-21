import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class GuestSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    last_active_at: datetime
    expires_at: datetime
    is_new: bool = False
