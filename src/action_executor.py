import asyncio
import time
import tempfile
import os
from typing import Optional, Dict, Any
from browser_controller import BrowserController
from models import TaskPlan, TaskStep, TaskResult, ActionType


class ActionExecutor:
    """
    Maps TaskStep actions to Playwright operations and handles execution:
    - Navigate, click, fill, search, wait actions
    - Basic failure handling (element not found, timeout)
    - Simple success/failure reporting
    - NEW: Step validation with Gemini Vision and adaptive step insertion
    """
    
    def __init__(self, browser_controller: BrowserController, gemini_client=None):
        """
        Initialize action executor
        
        Args:
            browser_controller: BrowserController instance
            gemini_client: GeminiClient for step validation and adaptation
        """
        self.browser = browser_controller
        self.gemini_client = gemini_client
        self.execution_start_time = None
        
    async def execute_task_plan(self, task_plan: TaskPlan) -> TaskResult:
        """
        Execute complete task plan with adaptive step validation
        
        Args:
            task_plan: TaskPlan with steps to execute
            
        Returns:
            TaskResult with execution results
        """
        print(f"\n🚀 Starting task execution: {task_plan.primary_goal}")
        print(f"Target website: {task_plan.website}")
        print(f"Total steps: {len(task_plan.steps)}")
        
        self.execution_start_time = time.time()
        steps_completed = 0
        
        # Convert to list for dynamic modification
        steps = list(task_plan.steps)
        current_step_index = 0
        
        try:
            # Execute each step in sequence with adaptive validation
            while current_step_index < len(steps):
                step = steps[current_step_index]
                step_number = current_step_index + 1
                print(f"\n📋 Step {step_number}/{len(steps)}: {step.description}")
                
                success = await self._execute_step(step)
                
                if success:
                    print(f"✅ Step {step_number} executed successfully")
                    
                    # NEW: Validate step completion with Gemini Vision
                    if self.gemini_client:
                        validation_result = await self._validate_step_completion(step, task_plan.primary_goal)
                        
                        if validation_result["completed"]:
                            print(f"🎯 Step {step_number} validation: COMPLETED")
                            steps_completed += 1
                            
                            # Automatic delay after successful step
                            await self._apply_step_delay(step)
                            
                        else:
                            print(f"🔄 Step {step_number} validation: NEEDS ADAPTATION")
                            print(f"Reason: {validation_result['reason']}")
                            
                            # Generate and insert new step
                            new_step = await self._generate_adaptive_step(step, validation_result, task_plan.primary_goal)
                            
                            if new_step:
                                print(f"➕ Inserting adaptive step: {new_step.description}")
                                steps.insert(current_step_index + 1, new_step)
                            else:
                                print("⚠️  Could not generate adaptive step, continuing...")
                                steps_completed += 1
                    else:
                        # No Gemini client available, assume step completed
                        steps_completed += 1
                        await self._apply_step_delay(step)
                else:
                    print(f"❌ Step {step_number} failed")
                    # For Phase 1.3, we stop on first failure
                    execution_time = time.time() - self.execution_start_time
                    return TaskResult(
                        success=False,
                        execution_time=execution_time,
                        error_message=f"Step {step_number} failed: {step.description}",
                        steps_completed=steps_completed
                    )
                
                current_step_index += 1
            
            # All steps completed successfully
            execution_time = time.time() - self.execution_start_time
            
            # Check success criteria (basic validation)
            final_result = await self._validate_success(task_plan.success_criteria)
            
            return TaskResult(
                success=True,
                execution_time=execution_time,
                final_result=final_result,
                steps_completed=steps_completed
            )
            
        except Exception as e:
            execution_time = time.time() - self.execution_start_time
            print(f"❌ Task execution failed with exception: {e}")
            
            return TaskResult(
                success=False,
                execution_time=execution_time,
                error_message=f"Execution exception: {str(e)}",
                steps_completed=steps_completed
            )
    
    async def _validate_step_completion(self, step: TaskStep, primary_goal: str) -> Dict[str, Any]:
        """
        NEW: Validate if a step was completed successfully using Gemini Vision
        
        Args:
            step: The step that was just executed
            primary_goal: The overall task goal for context
            
        Returns:
            Dict with 'completed' (bool) and 'reason' (str) keys
        """
        try:
            # Take screenshot
            screenshot_path = await self._take_temporary_screenshot()
            if not screenshot_path:
                return {"completed": True, "reason": "Could not take screenshot, assuming success"}
            
            # Read screenshot data
            with open(screenshot_path, 'rb') as f:
                image_bytes = f.read()
            
            # Create validation prompt
            prompt = self._create_step_validation_prompt(step, primary_goal)
            
            # Call Gemini Vision
            from google.genai import types
            
            response = self.gemini_client.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[
                    types.Part.from_bytes(
                        data=image_bytes,
                        mime_type='image/jpeg',
                    ),
                    prompt
                ]
            )
            
            # Clean up temporary file
            os.unlink(screenshot_path)
            
            # Parse response
            response_text = response.text.strip().lower()
            
            if "completed: yes" in response_text:
                return {"completed": True, "reason": "Step validation successful"}
            elif "completed: no" in response_text:
                # Extract reason
                lines = response.text.strip().split('\n')
                reason = "Step needs adaptation"
                for line in lines:
                    if line.strip().startswith("Reason:"):
                        reason = line.replace("Reason:", "").strip()
                        break
                return {"completed": False, "reason": reason}
            else:
                # Default to completed if unclear
                return {"completed": True, "reason": "Unclear validation result, assuming success"}
                
        except Exception as e:
            print(f"⚠️  Step validation failed: {e}")
            return {"completed": True, "reason": "Validation error, assuming success"}
    
    async def _generate_adaptive_step(self, original_step: TaskStep, validation_result: Dict[str, Any], primary_goal: str) -> Optional[TaskStep]:
        """
        NEW: Generate a new adaptive step based on validation failure
        
        Args:
            original_step: The step that didn't complete as expected
            validation_result: Result from step validation
            primary_goal: Overall task goal
            
        Returns:
            New TaskStep or None if generation fails
        """
        try:
            # Take another screenshot for context
            screenshot_path = await self._take_temporary_screenshot()
            if not screenshot_path:
                return None
            
            # Read screenshot data
            with open(screenshot_path, 'rb') as f:
                image_bytes = f.read()
            
            # Create adaptive step generation prompt
            prompt = self._create_adaptive_step_prompt(original_step, validation_result, primary_goal)
            
            # Call Gemini Vision
            from google.genai import types
            
            response = self.gemini_client.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[
                    types.Part.from_bytes(
                        data=image_bytes,
                        mime_type='image/jpeg',
                    ),
                    prompt
                ]
            )
            
            # Clean up temporary file
            os.unlink(screenshot_path)
            
            # Parse the response to create a new TaskStep
            return self._parse_adaptive_step_response(response.text.strip())
            
        except Exception as e:
            print(f"⚠️  Adaptive step generation failed: {e}")
            return None
    
    async def _take_temporary_screenshot(self) -> Optional[str]:
        """Take a screenshot and return the temporary file path"""
        try:
            # Create temporary file
            temp_file = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
            temp_file.close()
            
            # Take screenshot
            success = await self.browser.take_screenshot(temp_file.name, full_page=False)
            if success:
                return temp_file.name
            else:
                os.unlink(temp_file.name)
                return None
                
        except Exception as e:
            print(f"⚠️  Screenshot failed: {e}")
            return None
    
    def _create_step_validation_prompt(self, step: TaskStep, primary_goal: str) -> str:
        """Create prompt for step validation"""
        return f"""You are validating if a web automation step was completed successfully.

OVERALL GOAL: {primary_goal}
STEP THAT WAS EXECUTED: {step.description}
ACTION TYPE: {step.action}
TARGET: {step.target}
VALUE: {step.value}

Look at this screenshot and determine if the step was completed successfully.

VALIDATION CRITERIA:
- For NAVIGATE: Did the page load and show the expected website?
- For SEARCH: Did search results appear for the query?
- For CLICK: Did clicking lead to the expected state (new page, modal, form, etc.)?
- For FILL: Was the input field filled with the expected value? Was the form submitted after filling?
- For SELECT: Was the correct option selected from dropdown?

IMPORTANT: A step is considered INCOMPLETE if:
- Additional user choices are required (like selecting size, color, etc.)
- Modal dialogs appeared that need handling
- Forms require more fields to be filled
- Error messages appeared
- The page didn't change as expected
- Required selections/confirmations are pending

RESPONSE FORMAT:
Completed: YES or NO
Reason: [Brief explanation of why the step is/isn't complete]

Be strict - if anything requires user action or further steps, mark as NO."""

    def _create_adaptive_step_prompt(self, original_step: TaskStep, validation_result: Dict[str, Any], primary_goal: str) -> str:
        """Create prompt for generating adaptive steps"""
        return f"""You need to generate the NEXT SINGLE ATOMIC STEP to continue the web automation task.

OVERALL GOAL: {primary_goal}
PREVIOUS STEP: {original_step.description} (Action: {original_step.action})
WHY IT'S INCOMPLETE: {validation_result['reason']}

Looking at this current page state, what is the SINGLE MOST IMPORTANT next action needed?

RULES FOR THE NEXT STEP:
1. ATOMIC: Only ONE action (click ONE element, fill ONE field, etc.)
2. IMMEDIATE: Handle what's visible NOW on the page
3. LOGICAL: Move towards completing the overall goal
4. If required captcha, find another website and navigate there. DO NOT ATTEMPT TO SOLVE IT

COMMON SCENARIOS:
- Size/color selection needed → Click the appropriate option
- Modal dialog appeared → Click confirm/continue button  
- Form field required → Fill the specific field
- Dropdown needs selection → Select appropriate option
- Cart/booking requires confirmation → Click proceed/confirm

RESPONSE FORMAT:
Action: [navigate|click|fill|search|select|wait]
Target: [Element description in natural language]
Value: [If fill/search/select, the value to use]
Description: [Human readable description of this single step]

Provide ONLY this format, nothing else."""

    def _parse_adaptive_step_response(self, response_text: str) -> Optional[TaskStep]:
        """Parse Gemini response into a TaskStep"""
        try:
            lines = response_text.split('\n')
            action = None
            target = None
            value = ""
            description = None
            
            for line in lines:
                line = line.strip()
                if line.startswith("Action:"):
                    action = line.replace("Action:", "").strip().lower()
                elif line.startswith("Target:"):
                    target = line.replace("Target:", "").strip()
                elif line.startswith("Value:"):
                    value = line.replace("Value:", "").strip()
                elif line.startswith("Description:"):
                    description = line.replace("Description:", "").strip()
            
            # Validate required fields
            if not action or not target or not description:
                print(f"⚠️  Invalid adaptive step response: missing required fields")
                return None
            
            # Map action string to ActionType
            action_mapping = {
                "navigate": ActionType.NAVIGATE,
                "click": ActionType.CLICK,
                "fill": ActionType.FILL,
                "search": ActionType.SEARCH,
                "select": ActionType.SELECT,
                "wait": ActionType.WAIT,
                "extract": ActionType.EXTRACT
            }
            
            if action not in action_mapping:
                print(f"⚠️  Invalid action type: {action}")
                return None
            
            return TaskStep(
                action=action_mapping[action],
                target=target,
                value=value,
                description=description
            )
            
        except Exception as e:
            print(f"⚠️  Failed to parse adaptive step: {e}")
            return None

    async def _apply_step_delay(self, step: TaskStep):
        """Apply appropriate delay after successful step"""
        if step.action == ActionType.NAVIGATE:
            await asyncio.sleep(2)  # Longer delay after navigation
        elif step.action in [ActionType.SEARCH, ActionType.CLICK]:
            await asyncio.sleep(1.5)  # Medium delay after search/click
        else:
            await asyncio.sleep(0.5)  # Short delay for other actions
    
    async def _execute_step(self, step: TaskStep) -> bool:
        """
        Execute individual task step
        
        Args:
            step: TaskStep to execute
            
        Returns:
            bool: True if step successful, False otherwise
        """
        try:
            if step.action == ActionType.NAVIGATE:
                return await self._execute_navigate(step)
            
            elif step.action == ActionType.CLICK:
                return await self._execute_click(step)
            
            elif step.action == ActionType.FILL:
                return await self._execute_fill(step)
            
            elif step.action == ActionType.SEARCH:
                return await self._execute_search(step)
            
            elif step.action == ActionType.WAIT:
                return await self._execute_wait(step)
            
            elif step.action == ActionType.EXTRACT:
                return await self._execute_extract(step)
            
            elif step.action == ActionType.SELECT:
                return await self._execute_select(step)
            
            else:
                print(f"❌ Unsupported action type: {step.action}")
                return False
                
        except Exception as e:
            print(f"❌ Step execution failed: {e}")
            return False
    
    async def _execute_navigate(self, step: TaskStep) -> bool:
        """Execute navigation action"""
        print(f"🌐 Navigating to: {step.target}")
        return await self.browser.navigate(step.target)
    
    async def _execute_click(self, step: TaskStep) -> bool:
        """Execute click action with Phase 2.1 smart element finding"""
        print(f"👆 Clicking: {step.target}")
        
        # Create better context based on target description
        context = self._create_click_context(step.target, step.description)
        
        # Phase 2.1: Use smart element finder first
        element = await self.browser.find_element_smart(
            step.target, 
            context=context,
            timeout=5000
        )
        
        # Fallback to original methods if smart finder fails
        if not element:
            element = await self.browser.find_element_by_text(step.target)
        
        if not element:
            element = await self.browser.find_element_by_selector(step.target)
        
        if element:
            return await self.browser.click_element(element)
        else:
            print(f"❌ Could not find element to click: {step.target}")
            return False
    
    async def _execute_fill(self, step: TaskStep) -> bool:
        """Execute fill action with Phase 2.1 smart element finding"""
        print(f"✏️  Filling '{step.target}' with: {step.value}")
        
        # Create better context
        context = f"filling input field '{step.target}' with value '{step.value}'"
        
        # Phase 2.1: Use smart element finder first
        element = await self.browser.find_element_smart(
            step.target, 
            context=context,
            timeout=5000
        )
        
        # Fallback to original methods if smart finder fails
        if not element:
            element = await self.browser.find_element_by_text(step.target)
        
        if not element:
            # Try common input selectors
            selectors = [
                step.target,  # Direct selector
                f"input[placeholder*='{step.target}' i]",  # Placeholder match
                f"input[name*='{step.target}' i]",         # Name match
                f"textarea[placeholder*='{step.target}' i]", # Textarea
                f"[aria-label*='{step.target}' i]"         # Aria label
            ]
            
            for selector in selectors:
                element = await self.browser.find_element_by_selector(selector)
                if element:
                    break
        
        if element:
            return await self.browser.fill_element(element, step.value)
        else:
            print(f"❌ Could not find element to fill: {step.target}")
            return False
    
    async def _execute_search(self, step: TaskStep) -> bool:
        """Execute search action (fill + submit)"""
        print(f"🔍 Searching for: {step.value}")
        
        # Wait for page to be fully loaded before searching
        await asyncio.sleep(1)
        
        # First, find and fill the search input
        search_element = await self._find_search_element(step.target)
        
        if not search_element:
            print(f"❌ Could not find search element: {step.target}")
            return False
        
        # Fill the search field
        fill_success = await self.browser.fill_element(search_element, step.value)
        if not fill_success:
            return False
        
        # Try to submit by pressing Enter
        try:
            await search_element.press('Enter')
            print("✅ Search submitted with Enter key")
            
            # Wait a moment for search results to load
            await asyncio.sleep(3)
            return True
            
        except Exception as e:
            print(f"⚠️  Enter key failed, trying to find search button: {e}")
            
            # Fallback: try to find and click search button
            search_buttons = [
                "Search",
                "button[type='submit']",
                "input[type='submit']",
                "[aria-label*='search' i]"
            ]
            
            for button_text in search_buttons:
                button = await self.browser.find_element_by_text(button_text)
                if not button:
                    button = await self.browser.find_element_by_selector(button_text)
                
                if button:
                    click_success = await self.browser.click_element(button)
                    if click_success:
                        print("✅ Search submitted with button click")
                        await asyncio.sleep(3)
                        return True
            
            print("❌ Could not submit search")
            return False
    
    async def _find_search_element(self, target: str) -> Optional[Any]:
        """Find search input element using general-purpose strategies"""
        
        # Use smart element finder with intelligent context
        element = await self.browser.find_element_smart(
            target, 
            context="finding search input field for entering search query",
            timeout=5000
        )
        
        if element:
            # Verify it's actually an input element that can be filled
            try:
                tag_name = await element.evaluate('el => el.tagName.toLowerCase()')
                input_type = await element.evaluate('el => el.type || "text"')
                if tag_name in ['input', 'textarea'] and input_type in ['text', 'search', 'email']:
                    print(f"✅ Found verified search input element")
                    return element
                else:
                    print(f"⚠️  Found element is not a fillable input field: {tag_name}")
            except:
                pass
        
        # Fallback: Try to find any reasonable input field
        fallback_selectors = [
            "input[type='search']",
            "[role='searchbox']", 
            "[role='textbox']",
            "input[type='text']",
            "textarea"
        ]
        
        for selector in fallback_selectors:
            try:
                element = await self.browser.find_element_by_selector(selector)
                if element:
                    print(f"✅ Found search input with fallback selector: {selector}")
                    return element
            except:
                continue
        
        print(f"❌ Could not find any suitable search input element")
        return None
    
    async def _execute_wait(self, step: TaskStep) -> bool:
        """Execute wait action"""
        print(f"⏳ Waiting for: {step.target}")
        
        # Extract timeout from target if specified (e.g., "5 seconds")
        timeout = 5000  # Default 5 seconds
        
        if "second" in step.target.lower():
            import re
            match = re.search(r'(\d+)', step.target)
            if match:
                timeout = int(match.group(1)) * 1000
        
        # Handle common wait scenarios
        target_lower = step.target.lower()
        
        if any(phrase in target_lower for phrase in ["page load", "loading", "timeout", "page to load", "fully load"]):
            # Simple time-based wait for page loading
            await asyncio.sleep(timeout / 1000)
            print(f"✅ Waited {timeout/1000} seconds for page loading")
            return True
        elif "search results" in target_lower:
            # Wait for search results - look for common result indicators
            await asyncio.sleep(2)  # Give time for results to load
            print("✅ Waited for search results")
            return True
        else:
            # Try to wait for specific element
            element = await self.browser.wait_for_element(step.target, timeout)
            if element:
                print(f"✅ Found element: {step.target}")
                return True
            else:
                print(f"⚠️  Element '{step.target}' not found, continuing anyway...")
                await asyncio.sleep(1)  # Small delay and continue
                return True  # Don't fail the entire task for wait steps
    
    async def _execute_extract(self, step: TaskStep) -> bool:
        """Execute extract action (basic implementation)"""
        print(f"📄 Extracting: {step.target}")
        
        # For Phase 1.3, just verify element exists
        element = await self.browser.find_element_by_text(step.target)
        if not element:
            element = await self.browser.find_element_by_selector(step.target)
        
        if element:
            print("✅ Target element found for extraction")
            return True
        else:
            print(f"❌ Could not find element to extract: {step.target}")
            return False
    
    async def _execute_select(self, step: TaskStep) -> bool:
        """Execute select action (basic implementation)"""
        print(f"📋 Selecting: {step.value} from {step.target}")
        
        # Find the select element
        element = await self.browser.find_element_by_text(step.target)
        if not element:
            element = await self.browser.find_element_by_selector(step.target)
        
        if element:
            try:
                await element.select_option(label=step.value)
                print(f"✅ Selected option: {step.value}")
                return True
            except Exception as e:
                print(f"❌ Selection failed: {e}")
                return False
        else:
            print(f"❌ Could not find select element: {step.target}")
            return False
    
    async def _validate_success(self, success_criteria: str) -> str:
        """
        Basic success validation
        
        Args:
            success_criteria: Success criteria to check
            
        Returns:
            str: Description of current state
        """
        try:
            current_url = await self.browser.get_current_url()
            page_title = await self.browser.get_page_title()
            
            result = f"Final URL: {current_url}\nPage Title: {page_title}"
            
            # Basic validation checks
            if "search results" in success_criteria.lower():
                if "search" in current_url.lower() or "results" in page_title.lower():
                    result += "\n✅ Search results appear to be displayed"
                else:
                    result += "\n⚠️  Search results validation inconclusive"
            
            elif "page load" in success_criteria.lower():
                if current_url and page_title:
                    result += "\n✅ Page loaded successfully"
                else:
                    result += "\n⚠️  Page load validation inconclusive"
            
            return result
            
        except Exception as e:
            return f"Validation error: {str(e)}"
    
    def _create_click_context(self, target: str, description: str) -> str:
        """Create better context for click actions"""
        target_lower = target.lower()
        desc_lower = description.lower() if description else ""
        
        # General purpose context creation
        if 'button' in target_lower:
            return f"clicking button: {target}"
        elif 'link' in target_lower:
            return f"clicking link: {target}"
        elif any(word in target_lower for word in ['first', 'result', 'item']):
            return f"clicking on element in results: {target}"
        elif 'search' in target_lower or 'search' in desc_lower:
            return "clicking search-related element"
        else:
            return f"clicking element to {description}" if description else f"clicking element: {target}"