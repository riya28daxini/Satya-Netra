from pydantic import BaseModel


class RunDetectionResponse(BaseModel):
    status: str
    message: str
    beneficiary_count: int
