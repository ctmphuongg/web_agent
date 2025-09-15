#!/usr/bin/env python3
"""
Simple Integration Test - Interactive Browser Agent
Takes user input and executes the task while keeping browser open
"""

import asyncio
import sys
from browser_controller import BrowserController
from gemini_client import GeminiClient
from action_executor import ActionExecutor


async def run_interactive_test():
    """Run interactive test with user input"""
    print("🤖 Interactive Browser Agent - Reliability First")
    print("=" * 50)
    
    # Get user input
    if len(sys.argv) > 1:
        # Use command line argument
        user_query = " ".join(sys.argv[1:])
    else:
        # Interactive input
        user_query = input("Enter your search/task query: ").strip()
    
    if not user_query:
        print("❌ No query provided")
        return
    
    print(f"🎯 Task: {user_query}")
    print("-" * 50)
    
    # Initialize components
    try:
        # Try to initialize Gemini client
        gemini_client = None
        try:
            gemini_client = GeminiClient()
            print("✅ Gemini client initialized - Using AI-powered planning")
        except Exception as e:
            print(f"⚠️  Gemini not available: {e}")
            print("   Using fallback planning...")
        
        # Initialize browser (keep open)
        browser = BrowserController(headless=False, gemini_client=gemini_client)
        
        if not await browser.start():
            print("❌ Failed to start browser")
            return
            
        print("✅ Browser started successfully")
        
        # Parse the task
        print("\n📋 Parsing task...")
        if gemini_client:
            task_plan = gemini_client.parse_task(user_query)
            if task_plan:
                print(f"✅ AI parsed task: {task_plan.primary_goal}")
                print(f"   Target website: {task_plan.website}")
                print(f"   Steps planned: {len(task_plan.steps)}")
            else:
                print("❌ AI parsing failed, using fallback")
                task_plan = gemini_client._create_fallback_plan(user_query)
        else:
            # Create simple fallback
            from models import TaskPlan, TaskStep, ActionType
            
            # Determine if it's shopping or search
            query_lower = user_query.lower()
            if any(word in query_lower for word in ['buy', 'purchase', 'shop']):
                # Shopping task
                task_plan = TaskPlan(
                    primary_goal=f"Shop for: {user_query}",
                    website="amazon.com",
                    steps=[
                        TaskStep(
                            action=ActionType.NAVIGATE,
                            target="https://amazon.com",
                            description="Navigate to Amazon"
                        ),
                        TaskStep(
                            action=ActionType.SEARCH,
                            target="search box",
                            value=user_query.replace("buy", "").replace("purchase", "").strip(),
                            description=f"Search for: {user_query}"
                        )
                    ],
                    success_criteria="Search results displayed"
                )
            else:
                # Search task
                task_plan = TaskPlan(
                    primary_goal=f"Search for: {user_query}",
                    website="duckduckgo.com",
                    steps=[
                        TaskStep(
                            action=ActionType.NAVIGATE,
                            target="https://duckduckgo.com",
                            description="Navigate to DuckDuckGo"
                        ),
                        TaskStep(
                            action=ActionType.SEARCH,
                            target="search box",
                            value=user_query,
                            description=f"Search for: {user_query}"
                        )
                    ],
                    success_criteria="Search results displayed"
                )
            print("✅ Fallback task plan created")
        
        # Display plan
        print(f"\n📋 Execution Plan:")
        for i, step in enumerate(task_plan.steps, 1):
            print(f"   {i}. {step.description}")
        
        # Execute the task
        print(f"\n🚀 Executing task...")
        executor = ActionExecutor(browser, gemini_client)
        result = await executor.execute_task_plan(task_plan)
        
        # Show results
        print(f"\n📊 Results:")
        if result.success:
            print(f"✅ Task completed successfully!")
            print(f"   Execution time: {result.execution_time:.2f} seconds")
            print(f"   Steps completed: {result.steps_completed}/{len(task_plan.steps)}")
            
        else:
            print(f"❌ Task failed: {result.error_message}")
            print(f"   Steps completed: {result.steps_completed}/{len(task_plan.steps)}")
        
        # Keep browser open
        print(f"\n🌐 Browser is kept open for your inspection")
        print(f"   Current URL: {await browser.get_current_url()}")
        print(f"   Page title: {await browser.get_page_title()}")
        
        print("\n" + "=" * 50)
        print("Press Enter to close browser and exit...")
        input()
        
    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        
    finally:
        if 'browser' in locals():
            await browser.stop()
            print("✅ Browser closed")


if __name__ == "__main__":
    print("🚀 Starting Simple Integration Test")
    asyncio.run(run_interactive_test())
