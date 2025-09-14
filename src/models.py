from pydantic import BaseModel, validator
from typing import List, Literal
from enum import Enum

class ActionType(str, Enum):
    NAVIGATE = "navigate"
    CLICK = "click" 
    FILL = "fill"
    SEARCH = "search"
    SELECT = "select"
    WAIT = "wait"
    EXTRACT = "extract"

class TaskStep(BaseModel):
    action: ActionType
    target: str  # Element description or URL
    value: str = ""  # Value for fill/search actions
    description: str  # Human-readable step description
    
    @validator('target')
    def target_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("Target cannot be empty")
        return v.strip()

class TaskPlan(BaseModel):
    primary_goal: str
    website: str  # Target website domain
    steps: List[TaskStep]
    success_criteria: str
    
    @validator('steps')
    def steps_not_empty(cls, v):
        if not v:
            raise ValueError("Steps list cannot be empty")
        return v
        
    @validator('website')
    def clean_website(cls, v):
        # Clean up website format
        v = v.lower().strip()
        if v.startswith('http'):
            # Extract domain from full URL
            from urllib.parse import urlparse
            return urlparse(v).netloc
        return v

class TaskResult(BaseModel):
    success: bool
    execution_time: float
    final_result: str = ""
    error_message: str = ""
    steps_completed: int = 0