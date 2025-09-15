from pydantic import BaseModel, validator
from typing import List, Literal, Optional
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
    adaptations_made: int = 0  # New: track how many adaptive steps were added
    
# New models for step validation system

class ValidationStatus(str, Enum):
    SUCCESS = "success"
    BLOCKED = "blocked" 
    NEEDS_ADDITIONAL_STEPS = "needs_additional_steps"
    ERROR = "error"
    RETRY_NEEDED = "retry_needed"

class StepResult(BaseModel):
    """Result of executing a single step with validation"""
    original_step: TaskStep
    execution_success: bool
    validation_status: ValidationStatus
    validation_analysis: str
    validation_confidence: float
    additional_steps: Optional[List[TaskStep]] = None
    retry_original: bool = False
    error_details: str = ""
    
class PageState(BaseModel):
    """Rich page state capture for validation analysis"""
    url: str
    title: str
    interactive_elements: List[str]
    form_analysis: dict  # Form fields, required fields, etc.
    error_messages: List[str]
    blocking_elements: List[str] 
    page_content_summary: str
    cart_or_booking_state: str = ""
    
class ValidationResult(BaseModel):
    """Result of step validation analysis"""
    status: ValidationStatus
    analysis: str
    confidence: float  # 0.0 to 1.0
    additional_steps: Optional[List[TaskStep]] = None
    retry_original: bool = False
    error_details: str = ""