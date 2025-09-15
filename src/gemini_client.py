import google.genai as genai
import json
import os
from typing import Optional
from pydantic import ValidationError
import re

from models import TaskPlan, TaskStep, ActionType

class GeminiClient:
    def __init__(self, api_key: str = None):
        # Get API key from parameter or environment
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        if not self.api_key:
            raise ValueError("Gemini API key not provided. Set GEMINI_API_KEY environment variable.")
        
        self.client = genai.Client()
        self.model_name = "gemini-2.5-flash"
    
    def _create_task_parsing_prompt(self, user_request: str) -> str:
        """Create structured prompt for task parsing"""
        return f"""You are an expert web automation assistant that can navigate ANY website and perform ANY task. Analyze the user request and create a comprehensive execution plan.

USER REQUEST: \"{user_request}\"

You must respond with valid JSON matching this EXACT schema:

{{
    "primary_goal": "clear description of the main objective",
    "website": "most appropriate website domain for this task",
    "steps": [
        {{
            "action": "navigate",
            "target": "https://duckduckgo.com",
            "value": "",
            "description": "Go to DuckDuckGo search engine homepage"
        }},
        {{
            "action": "search",
            "target": "search box",
            "value": "{user_request}",
            "description": "Search DuckDuckGo for relevant websites or resources to achieve the task"
        }},
        {{
            "action": "click",
            "target": "first relevant result",
            "value": "",
            "description": "Open the first appropriate result that can fulfill the task"
        }}
    ],
    "success_criteria": "how to verify task completion"
}}

AVAILABLE ACTIONS:
- navigate: Go to a URL
- click: Click an element (buttons, links, etc.)
- fill: Type into an input field
- search: Perform a search (combination of fill + submit)
- select: Choose from dropdown/select element
- wait: Wait for element/page state
- extract: Get information from page

INTELLIGENT WEBSITE SELECTION:
- Choose the most appropriate website based on the task type
- For shopping: use major e-commerce platforms
- For information: use search engines or specialized sites, avoid Google
- For bookings: use Booking.com, avoid Expedia
- For restaurants: use OpenTable
- For social: use relevant social media platforms
- Always choose well-known, reliable websites
- Try to use websites that do not use Captcha (duckduckgo instead of google for example)

TASK BREAKDOWN INTELLIGENCE - COMPLETE THE FULL USER JOURNEY:
1. ANALYZE the user intent - what is the END GOAL they want to achieve?
2. CHOOSE the most appropriate website for the task
3. BREAK DOWN the task into a COMPLETE workflow that gets to the final desired state
4. DO NOT stop at search results - continue to the final action
5. INCLUDE wait steps after navigation and before critical actions
6. END at a state where the user just needs to provide personal information

COMPLETE WORKFLOW EXAMPLES:
- "Buy X" → navigate to duckduckgo → search terms → click website → add to cart → go to checkout → STOP (ready for user payment info)
- "Book hotel" → navigate to duckduckgo → search terms → click website -> search on website → select hotel select dates → click book → STOP (ready for user details)
- "Find movie rating" → navigate to imdb → search movie → click movie → STOP (rating displayed)

ELEMENT DESCRIPTION GUIDELINES:
- Use natural language: "search box", "sign in button", "first result", "add to cart button"
- Be descriptive: "movie title", "price", "rating", "availability", "book now button"
- Include context: "search results", "product page", "checkout form", "confirmation page"
- For product selection: "first product", "top result", "first basketball", "first hotel"
- Avoid technical selectors - let the system find elements intelligently
- Please use 2025 for the year in booking

STEP SEQUENCING FOR COMPLETE WORKFLOWS:
1. Navigate to appropriate website
2. Search for the item/service
3. Click on first relevant result
4. Take the main action (add to cart, book, reserve, etc.)
5. Navigate to checkout/booking form
6. STOP at the point where user needs to enter personal information

IMPORTANT: Do NOT include explicit "wait" steps - the system will automatically add delays between actions

EXAMPLES OF GOOD ELEMENT DESCRIPTIONS:
- "search box" or "search field" (not "#searchInput")
- "first search result" or "top result"
- "movie rating" or "IMDb rating"
- "book now button" or "reserve table button"
- "price" or "cost" or "total price"
- "add to cart" or "buy now"
- "checkout button" or "proceed to checkout"

RESPOND WITH VALID JSON ONLY - NO OTHER TEXT."""

    def extract_json_from_markdown(self, text: str) -> str:
        """Extract JSON object from Markdown code block if present"""
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", text)
        if match:
            return match.group(1)
        return text

    def parse_task(self, user_request: str) -> Optional[TaskPlan]:
        """Parse user request into structured TaskPlan (single request, no retry)"""
        prompt = self._create_task_parsing_prompt(user_request)
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            response_text = response.text.strip()
            print(f"Gemini response: {response_text[:200]}...")  # Debug output
            # Extract JSON from Markdown if needed
            json_str = self.extract_json_from_markdown(response_text)
            # Parse JSON
            json_data = json.loads(json_str)
            # Validate with Pydantic
            task_plan = TaskPlan(**json_data)
            print(f"Successfully parsed task: {task_plan.primary_goal}")
            return task_plan
        except ValidationError as e:
            print(f"Validation error: {e}")
            return self._create_fallback_plan(user_request)
        except Exception as e:
            print(f"API call failed: {e}")
            return self._create_fallback_plan(user_request)

    def _create_fallback_plan(self, user_request: str) -> TaskPlan:
        """Create an intelligent fallback plan when Gemini fails - GENERAL PURPOSE"""
        print("Creating intelligent fallback plan...")
        request_lower = user_request.lower()
        
        # Intelligent website selection based on task type
        if any(word in request_lower for word in ["weather", "temperature", "humidity", "forecast", "rain", "snow"]):
            # Weather-related query
            return TaskPlan(
                primary_goal=f"Get weather information: {user_request}",
                website="weather.com",
                steps=[
                    TaskStep(action=ActionType.NAVIGATE, target="https://weather.com", description="Navigate to Weather.com"),
                    TaskStep(action=ActionType.WAIT, target="page load", description="Wait for page to load"),
                    TaskStep(action=ActionType.SEARCH, target="search box", value=user_request, description=f"Search for weather: {user_request}")
                ],
                success_criteria="Weather information is displayed"
            )
        
        elif any(word in request_lower for word in ["movie", "film", "rating", "imdb", "actor", "director"]):
            # Movie/entertainment query
            return TaskPlan(
                primary_goal=f"Find movie information: {user_request}",
                website="imdb.com",
                steps=[
                    TaskStep(action=ActionType.NAVIGATE, target="https://imdb.com", description="Navigate to IMDb"),
                    TaskStep(action=ActionType.WAIT, target="page load", description="Wait for page to load"),
                    TaskStep(action=ActionType.SEARCH, target="search box", value=user_request, description=f"Search for movie: {user_request}")
                ],
                success_criteria="Movie information is displayed"
            )
        
        elif any(word in request_lower for word in ["buy", "purchase", "shop", "order", "product"]):
            # Shopping query - COMPLETE WORKFLOW
            product_name = user_request.replace("buy", "").replace("purchase", "").replace("shop for", "").replace("order", "").strip()
            return TaskPlan(
                primary_goal=f"Complete shopping workflow: {user_request}",
                website="amazon.com",
                steps=[
                    TaskStep(action=ActionType.NAVIGATE, target="https://amazon.com", description="Navigate to Amazon"),
                    TaskStep(action=ActionType.SEARCH, target="search box", value=product_name, description=f"Search for {product_name}"),
                    TaskStep(action=ActionType.CLICK, target="first product result", description="Click on first product result"),
                    TaskStep(action=ActionType.CLICK, target="Add to Cart", description="Add product to cart"),
                    TaskStep(action=ActionType.CLICK, target="cart", description="Go to shopping cart"),
                    TaskStep(action=ActionType.CLICK, target="Proceed to checkout", description="Proceed to checkout")
                ],
                success_criteria="Ready for user to enter payment information"
            )
        
        elif any(word in request_lower for word in ["hotel", "booking", "stay", "accommodation", "room"]):
            # Hotel booking query
            return TaskPlan(
                primary_goal=f"Find hotel booking: {user_request}",
                website="booking.com",
                steps=[
                    TaskStep(action=ActionType.NAVIGATE, target="https://booking.com", description="Navigate to Booking.com"),
                    TaskStep(action=ActionType.WAIT, target="page load", description="Wait for page to load"),
                    TaskStep(action=ActionType.SEARCH, target="search box", value=user_request, description=f"Search for hotels")
                ],
                success_criteria="Hotel search results are displayed"
            )
        
        elif any(word in request_lower for word in ["flight", "airplane", "airline", "travel", "trip"]):
            # Flight booking query
            return TaskPlan(
                primary_goal=f"Find flight information: {user_request}",
                website="expedia.com",
                steps=[
                    TaskStep(action=ActionType.NAVIGATE, target="https://expedia.com", description="Navigate to Expedia"),
                    TaskStep(action=ActionType.WAIT, target="page load", description="Wait for page to load"),
                    TaskStep(action=ActionType.CLICK, target="flights tab", description="Click on flights section")
                ],
                success_criteria="Flight search interface is displayed"
            )
        
        elif any(word in request_lower for word in ["restaurant", "reservation", "table", "dining", "book"]):
            # Restaurant reservation query
            return TaskPlan(
                primary_goal=f"Find restaurant reservation: {user_request}",
                website="opentable.com",
                steps=[
                    TaskStep(action=ActionType.NAVIGATE, target="https://opentable.com", description="Navigate to OpenTable"),
                    TaskStep(action=ActionType.WAIT, target="page load", description="Wait for page to load"),
                    TaskStep(action=ActionType.SEARCH, target="search box", value=user_request, description=f"Search for restaurants")
                ],
                success_criteria="Restaurant search results are displayed"
            )
        
        else:
            # General search fallback
            return TaskPlan(
                primary_goal=f"Search for information: {user_request}",
                website="google.com",
                steps=[
                    TaskStep(action=ActionType.NAVIGATE, target="https://google.com", description="Navigate to Google"),
                    TaskStep(action=ActionType.WAIT, target="page load", description="Wait for page to load"),
                    TaskStep(action=ActionType.SEARCH, target="search box", value=user_request, description=f"Search for: {user_request}")
                ],
                success_criteria="Search results are displayed"
            )

    def test_connection(self) -> bool:
        """Test if Gemini API is accessible (single request)"""
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents="Hello, respond with just 'OK'"
            )
            return "OK" in response.text
        except Exception as e:
            print(f"Connection test failed: {e}")
            return False