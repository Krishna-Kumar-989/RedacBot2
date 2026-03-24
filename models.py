from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime

class LoanModel(BaseModel):
    id: str = Field(default_factory=str, alias="_id")
    lender_id: int
    borrower_id: int
    amount: float
    interest_rate: float
    due_date: datetime
    status: str = "pending"  # pending, active, repaid, defaulted

class UserModel(BaseModel):
    discord_id: int = Field(..., alias="_id")
    balance: float = 0.0
    debt: float = 0.0
    received_welcome_bonus: bool = False
    active_loans: List[str] = []  # List of loan IDs
