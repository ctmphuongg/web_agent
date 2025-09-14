import asyncio
import time
from typing import Optional, Dict, Any
from browser_controller import BrowserController
from models import TaskPlan, TaskStep, TaskResult, ActionType


class ActionExecutor:
    """
    Maps TaskStep actions to Playwright operations and handles execution:
    - Navigate, click, fill, search, wait actions
    - Basic failure handling (element not found, timeout)
    - Simple success/failure reporting
    """
    
    def __init__(self, browser_controller: BrowserController):
        """
        Initialize action executor
        
        Args:
            browser_controller: BrowserController instance
        """
        self.browser = browser_controller
        self.execution_start_time = None
        
    async def execute_task_plan(self, task_plan: TaskPlan) -> TaskResult:
        """
        Execute complete task plan
        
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
        
        try:
            # Execute each step in sequence
            for i, step in enumerate(task_plan.steps, 1):
                print(f"\n📋 Step {i}/{len(task_plan.steps)}: {step.description}")
                
                success = await self._execute_step(step)
                
                if success:
                    steps_completed += 1
                    print(f"✅ Step {i} completed successfully")
                    
                    # Automatic delay after each successful step for page loading/stability
                    if step.action == ActionType.NAVIGATE:
                        await asyncio.sleep(2)  # Longer delay after navigation
                    elif step.action in [ActionType.SEARCH, ActionType.CLICK]:
                        await asyncio.sleep(1.5)  # Medium delay after search/click
                    else:
                        await asyncio.sleep(0.5)  # Short delay for other actions
                else:
                    print(f"❌ Step {i} failed")
                    # For Phase 1.3, we stop on first failure
                    execution_time = time.time() - self.execution_start_time
                    return TaskResult(
                        success=False,
                        execution_time=execution_time,
                        error_message=f"Step {i} failed: {step.description}",
                        steps_completed=steps_completed
                    )
            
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
