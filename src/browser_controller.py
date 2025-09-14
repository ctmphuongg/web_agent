import asyncio
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from typing import Optional, Dict, Any
import os
from smart_element_finder import SmartElementFinder

class BrowserController:
    """
    Basic Browser Controller for Phase 1.2
    
    Provides simple browser automation functionality:
    - Browser launch/close
    - Navigation
    - Element finding (by text, by selector) 
    - Basic actions (click, fill)
    """
    
    def __init__(self, headless: bool = True, browser_type: str = "chromium", gemini_client=None):
        """
        Initialize browser controller
        
        Args:
            headless: Run browser in headless mode
            browser_type: Browser type (chromium, firefox, webkit)
            gemini_client: Optional Gemini client for smart element finding
        """
        self.headless = headless
        self.browser_type = browser_type
        self.gemini_client = gemini_client
        
        # Browser instances
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        
        # Smart element finder (initialized when page is ready)
        self.smart_finder: Optional[SmartElementFinder] = None
        
        # Configuration
        self.default_timeout = 30000  # 30 seconds
        self.default_navigation_timeout = 30000
        
    async def start(self) -> bool:
        """
        Start browser instance
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            print(f"Starting {self.browser_type} browser (headless={self.headless})...")
            
            # Start Playwright
            self.playwright = await async_playwright().start()
            
            # Get browser launcher
            if self.browser_type == "chromium":
                browser_launcher = self.playwright.chromium
            elif self.browser_type == "firefox":
                browser_launcher = self.playwright.firefox
            elif self.browser_type == "webkit":
                browser_launcher = self.playwright.webkit
            else:
                raise ValueError(f"Unsupported browser type: {self.browser_type}")
            
            # Launch browser with anti-detection settings
            self.browser = await browser_launcher.launch(
                headless=self.headless,
                args=[
                    '--no-sandbox',
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                ] if self.browser_type == "chromium" else []
            )
            
            # Create context with realistic settings
            self.context = await self.browser.new_context(
                viewport={'width': 1280, 'height': 720},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            
            # Create page
            self.page = await self.context.new_page()
            
            # Set default timeouts
            self.page.set_default_timeout(self.default_timeout)
            self.page.set_default_navigation_timeout(self.default_navigation_timeout)
            
            # Initialize smart element finder
            self.smart_finder = SmartElementFinder(self.page, self.gemini_client)
            
            print("✅ Browser started successfully")
            return True
            
        except Exception as e:
            print(f"❌ Failed to start browser: {e}")
            await self.stop()
            return False
    
    async def stop(self) -> None:
        """Stop browser and cleanup resources"""
        try:
            if self.page:
                await self.page.close()
                self.page = None
                
            if self.context:
                await self.context.close()
                self.context = None
                
            if self.browser:
                await self.browser.close()
                self.browser = None
                
            if self.playwright:
                await self.playwright.stop()
                self.playwright = None
                
            print("✅ Browser stopped and cleaned up")
            
        except Exception as e:
            print(f"⚠️  Error during browser cleanup: {e}")
    
    async def navigate(self, url: str, timeout: Optional[int] = None) -> bool:
        """
        Navigate to URL
        
        Args:
            url: Target URL
            timeout: Navigation timeout in milliseconds
            
        Returns:
            bool: True if navigation successful, False otherwise
        """
        if not self.page:
            print("❌ Browser not started")
            return False
            
        try:
            print(f"Navigating to: {url}")
            
            # Ensure URL has protocol
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
                
            await self.page.goto(
                url, 
                timeout=timeout or self.default_navigation_timeout,
                wait_until='domcontentloaded'
            )
            
            print(f"✅ Successfully navigated to: {url}")
            return True
            
        except Exception as e:
            print(f"❌ Navigation failed: {e}")
            return False
    
    async def find_element_by_selector(self, selector: str, timeout: Optional[int] = None) -> Optional[Any]:
        """
        Find element by CSS selector
        
        Args:
            selector: CSS selector
            timeout: Wait timeout in milliseconds
            
        Returns:
            Element locator or None if not found
        """
        if not self.page:
            print("❌ Browser not started")
            return None
            
        try:
            element = await self.page.wait_for_selector(
                selector,
                timeout=timeout or 5000,
                state='visible'
            )
            return element
            
        except Exception as e:
            print(f"⚠️  Element not found with selector '{selector}': {e}")
            return None
    
    async def find_element_by_text(self, text: str, timeout: Optional[int] = None) -> Optional[Any]:
        """
        Find element by visible text content
        
        Args:
            text: Text to search for
            timeout: Wait timeout in milliseconds
            
        Returns:
            Element locator or None if not found
        """
        if not self.page:
            print("❌ Browser not started")
            return None
            
        try:
            # Try multiple text-based selectors
            selectors = [
                f"text={text}",
                f"text*={text}",  # Partial match
                f"[aria-label*='{text}' i]",  # Case insensitive aria-label
                f"[title*='{text}' i]",      # Case insensitive title
                f"button:has-text('{text}')", # Button with text
                f"a:has-text('{text}')"      # Link with text
            ]
            
            for selector in selectors:
                try:
                    element = await self.page.wait_for_selector(
                        selector,
                        timeout=timeout or 2000,
                        state='visible'
                    )
                    if element:
                        return element
                except:
                    continue
                    
            return None
            
        except Exception as e:
            print(f"⚠️  Element not found with text '{text}': {e}")
            return None
    
    async def find_element_smart(self, target: str, context: str = "", timeout: Optional[int] = None) -> Optional[Any]:
        """
        Phase 2.1: Smart element finding with multiple strategies and AI assistance
        
        Args:
            target: Element description or selector
            context: Additional context about what we're trying to do
            timeout: Wait timeout in milliseconds
            
        Returns:
            Element locator or None if not found
        """
        if not self.page or not self.smart_finder:
            print("❌ Browser or smart finder not initialized")
            return None
            
        return await self.smart_finder.find_element(target, context, timeout or 5000)
    
    async def click_element(self, element: Any) -> bool:
        """
        Click an element
        
        Args:
            element: Element to click
            
        Returns:
            bool: True if click successful, False otherwise
        """
        if not element:
            print("❌ No element provided for click")
            return False
            
        try:
            # Get current URL before click for verification
            url_before = self.page.url
            
            # Ensure element is visible and clickable
            # await element.wait_for(state='visible', timeout=5000)
            # await element.scroll_into_view_if_needed()
            
            # Perform the click
            await element.click()
            
            # Give a moment for navigation/changes
            await asyncio.sleep(1)
            
            # Check if URL changed or page updated
            url_after = self.page.url
            if url_before != url_after:
                print(f"✅ Element clicked successfully - navigated from {url_before.split('/')[-1]} to {url_after.split('/')[-1]}")
            else:
                print("✅ Element clicked successfully")
            
            return True
            
        except Exception as e:
            print(f"❌ Click failed: {e}")
            return False
    
    async def fill_element(self, element: Any, text: str, clear: bool = True) -> bool:
        """
        Fill element with text using robust interaction methods
        
        Args:
            element: Element to fill
            text: Text to type
            clear: Clear existing content first
            
        Returns:
            bool: True if fill successful, False otherwise
        """
        if not element:
            print("❌ No element provided for fill")
            return False
            
        try:
            # Wait for element to be ready and stable
            await element.wait_for(state='visible', timeout=5000)
            await asyncio.sleep(0.3)  # Wait for page stability
            
            success = False
            
            # Method 1: Standard Playwright fill
            try:
                if clear:
                    await element.click()
                    await asyncio.sleep(0.2)
                    await element.fill('')  # Clear first
                await element.fill(text)
                success = True
                print(f"✅ Element filled with standard method: '{text}'")
            except Exception as e1:
                print(f"⚠️  Standard fill failed: {e1}, trying typing method...")
                
                # Method 2: Click, select all, and type
                try:
                    await element.click()
                    await asyncio.sleep(0.2)
                    if clear:
                        await element.press('Control+a')  # Select all
                        await asyncio.sleep(0.1)
                    await element.type(text, delay=30)  # Type with small delay
                    success = True
                    print(f"✅ Element filled with typing method: '{text}'")
                except Exception as e2:
                    print(f"⚠️  Typing failed: {e2}, trying focus method...")
                    
                    # Method 3: Focus first approach
                    try:
                        await element.focus()
                        await asyncio.sleep(0.2)
                        if clear:
                            await element.press('Control+a')
                        await element.fill(text)
                        success = True
                        print(f"✅ Element filled with focus method: '{text}'")
                    except Exception as e3:
                        print(f"❌ All fill methods failed: {e3}")
            
            return success
            
        except Exception as e:
            print(f"❌ Fill operation failed: {e}")
            return False
    
    async def type_text(self, element: Any, text: str, delay: int = 50) -> bool:
        """
        Type text into element with human-like delay
        
        Args:
            element: Element to type into
            text: Text to type
            delay: Delay between keystrokes in milliseconds
            
        Returns:
            bool: True if typing successful, False otherwise
        """
        if not element:
            print("❌ No element provided for typing")
            return False
            
        try:
            await element.type(text, delay=delay)
            print(f"✅ Typed text: '{text}'")
            return True
            
        except Exception as e:
            print(f"❌ Typing failed: {e}")
            return False
    
    async def wait_for_element(self, selector: str, timeout: Optional[int] = None) -> Optional[Any]:
        """
        Wait for element to appear
        
        Args:
            selector: CSS selector to wait for
            timeout: Wait timeout in milliseconds
            
        Returns:
            Element locator or None if timeout
        """
        if not self.page:
            print("❌ Browser not started")
            return None
            
        try:
            element = await self.page.wait_for_selector(
                selector,
                timeout=timeout or 10000,
                state='visible'
            )
            return element
            
        except Exception as e:
            print(f"⚠️  Timeout waiting for element '{selector}': {e}")
            return None
    
    async def get_page_title(self) -> str:
        """Get current page title"""
        if not self.page:
            return ""
        try:
            return await self.page.title()
        except:
            return ""
    
    async def get_current_url(self) -> str:
        """Get current page URL"""
        if not self.page:
            return ""
        try:
            return self.page.url
        except:
            return ""
    
    async def take_screenshot(self, filename: str, full_page: bool = False) -> bool:
        """
        Take screenshot of current page
        
        Args:
            filename: Screenshot filename
            full_page: Capture full page or just viewport
            
        Returns:
            bool: True if screenshot taken successfully
        """
        if not self.page:
            print("❌ Browser not started")
            return False
            
        try:
            await self.page.screenshot(path=filename, full_page=full_page)
            print(f"✅ Screenshot saved: {filename}")
            return True
            
        except Exception as e:
            print(f"❌ Screenshot failed: {e}")
            return False
    
    # Context manager support for easy cleanup
    async def __aenter__(self):
        await self.start()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()
