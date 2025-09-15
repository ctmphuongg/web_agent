import asyncio
import re
from typing import Optional, List, Dict, Any, Tuple
from playwright.async_api import Page, Locator
from gemini_client import GeminiClient

class SmartElementFinder:
    """
    Provides advanced element finding strategies:
    - Multiple selector strategies (text, attributes, position, visual cues)
    - Gemini-assisted element disambiguation
    - Robust fallback mechanisms when elements not found
    """
    
    def __init__(self, page: Page, gemini_client: Optional[GeminiClient] = None):
        """
        Initialize smart element finder
        
        Args:
            page: Playwright page instance
            gemini_client: Optional Gemini client for AI-assisted disambiguation
        """
        self.page = page
        self.gemini_client = gemini_client
        # Cache to map text descriptions to actual elements
        self.element_cache: Dict[str, Locator] = {}
        
    async def find_element(self, target: str, context: str = "", timeout: int = 5000) -> Optional[Locator]:
        """
        Smart element finding with multiple strategies - RELIABILITY FIRST
        
        Args:
            target: Element description or selector
            context: Additional context about what we're trying to do
            timeout: Maximum time to wait for element
            
        Returns:
            Element locator or None if not found
        """
        print(f"🔍 Smart element search for: '{target}' (context: {context})")
        
        # RELIABILITY FIRST: Start with Gemini if available for complex scenarios
        if self.gemini_client and (context or len(target.split()) > 1):
            print("🤖 Using Gemini-first approach for complex element finding")
            element = await self._try_gemini_disambiguation(target, context, timeout)
            if element:
                return element
        
        # Strategy 2: Text-based search with variations
        element = await self._try_text_strategies(target, timeout)
        if element:
            return element

        # Strategy 4: Position-based search (relative positioning)
        element = await self._try_position_strategies(target, timeout)
        if element:
            return element
            
        # Strategy 6: Gemini-powered page analysis (final attempt)
        if self.gemini_client:
            element = await self._try_gemini_page_analysis(target, context, timeout)
            if element:
                return element
            
        print(f"❌ Could not find element: '{target}' after trying all strategies")
        return None
    
    async def _try_text_strategies(self, target: str, timeout: int) -> Optional[Locator]:
        """Try various text-based search strategies - GENERAL PURPOSE"""
        strategies = [
            # Exact text match
            f"text={target}",
            # Partial text match
            f"text*={target}",
            # Case insensitive partial match
            f":text-is('{target}')",
            # Text containing (more flexible)
            f":has-text('{target}')",
            # Button with text
            f"button:has-text('{target}')",
            # Link with text
            f"a:has-text('{target}')",
            # Input with value
            f"input[value='{target}']",
            # Label text
            f"label:has-text('{target}')",
            # Generic elements containing text
            f"*:has-text('{target}')"
        ]
        
        for strategy in strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(strategies))
                print(f"✅ Found with text strategy: {strategy}")
                return element
            except:
                continue
                
        return None
    
    async def _try_position_strategies(self, target: str, timeout: int) -> Optional[Locator]:
        """Try position-based search strategies (relative to other elements)"""
        position_strategies = [
            # Near labels
            f"label:has-text('{target}') + input",
            f"label:has-text('{target}') + textarea",
            f"label:has-text('{target}') + select",
            # Inside forms
            f"form input[placeholder*='{target}' i]",
            f"form button:has-text('{target}')",
            # Near headings
            f"h1:has-text('{target}') + *",
            f"h2:has-text('{target}') + *",
            f"h3:has-text('{target}') + *",
            # Inside specific containers
            f"[class*='search'] input",  # Search containers
            f"[class*='form'] input[placeholder*='{target}' i]",
            f"[class*='login'] input",   # Login forms
        ]
        
        for strategy in position_strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(position_strategies))
                print(f"✅ Found with position strategy: {strategy}")
                return element
            except:
                continue
                
        return None
    
    
    async def _try_gemini_disambiguation(self, target: str, context: str, timeout: int) -> Optional[Locator]:
        """Enhanced Gemini approach with cached element mapping"""
        try:
            # Step 1: Build cache of text descriptions to actual elements
            clickable_descriptions = await self._extract_comprehensive_clickable_texts()
            
            if not clickable_descriptions:
                print("⚠️  No clickable texts found")
                return None
            
            # Step 2: Create context for Gemini with numbered options
            numbered_options = "\n".join([f"{i+1}. {desc}" for i, desc in enumerate(clickable_descriptions)])
            
            prompt = f"""I need to find and interact with a web element. Here are the interactive elements currently visible on this page:

TARGET: {target}
CONTEXT: {context}

AVAILABLE OPTIONS:
{numbered_options}

TASK: Select the option number that best matches the target element I need to interact with.

GUIDELINES:
- Match based on *purpose*, not just literal text. If the target is "Departure date input field" but no input field exists, choose the element that would initiate or select the departure date (e.g., a button labeled with a date).
- Consider semantic meaning: dates, times, and locations might appear as specific values (e.g., "Sun 09/28") instead of generic labels like "Date" or "Calendar".
- Use CONTEXT to infer the type of interaction required (e.g., selecting a date vs. entering free text).
- Prefixes indicate element types: INPUT: (form fields), BUTTON: (clickable buttons), PRODUCT: (product links), NAV: (navigation links)
- Prefer the most *specific* and *directly relevant* match, even if the element type is slightly different from what is requested.
- If multiple similar options exist, prefer the cleanest/simplest one (least cluttered, most likely primary action).

FALLBACK RULES:
- If no perfect match exists, choose the element that is most likely to progress the flow toward completing the task.
- Do NOT leave the answer blank — always return the closest match.

RESPONSE FORMAT: Respond with ONLY the option NUMBER (e.g., "3" or "15"). Do not add explanations.

Your choice:"""
            
            response = self.gemini_client.client.models.generate_content(
                model=self.gemini_client.model_name,
                contents=prompt
            )
            
            raw_response = response.text.strip()
            
            # Parse the number response and get cached element
            try:
                choice_num = int(raw_response)
                if 1 <= choice_num <= len(clickable_descriptions):
                    chosen_desc = clickable_descriptions[choice_num - 1]
                    print(f"🎯 Gemini chose option {choice_num}: '{chosen_desc}'")
                    
                    # Get the cached element directly
                    if chosen_desc in self.element_cache:
                        cached_element = self.element_cache[chosen_desc]
                        
                        # Verify element is still valid and visible
                        try:
                            await cached_element.wait_for(state='visible', timeout=timeout)
                            print(f"✅ Found element with cached Gemini approach")
                            return cached_element
                        except:
                            print("⚠️  Cached element no longer valid")
                            
            except ValueError:
                print(f"⚠️  Gemini response not a valid number: '{raw_response}'")
                    
        except Exception as e:
            print(f"⚠️  Gemini disambiguation failed: {e}")
            
        return None
    

    async def _extract_comprehensive_clickable_texts(self) -> List[str]:
        """Extract clickable elements with priority-based selection, max 1000 elements"""
        texts = []
        seen_positions = set()
        self.element_cache.clear()  # Clear previous cache
        
        # Simplified priority selectors - most important first
        selectors = [
            # Forms & buttons (highest priority)
            ('input, textarea, select, button', 100, 'INPUT'),
            ('[role="button"], .btn, [class*="button"]', 50, 'BUTTON'),
            
            # Product/content links
            ('.product-title a, .product-name a, .search-result a, article a', 100, 'PRODUCT'),
            
            # Navigation
            ('nav a, header a, .navbar a, .menu a', 50, 'NAV'),
            
            # Other clickable elements
            ('a[href], [onclick], [tabindex]:not([tabindex="-1"])', 200, 'CLICKABLE'),
            
            # Interactive roles
            ('[role="tab"], [role="menuitem"], [aria-expanded], [aria-haspopup]', 50, 'INTERACTIVE')
        ]
        
        try:
            total_found = 0
            
            for selector, limit, prefix in selectors:
                if total_found >= 1000:
                    break
                    
                try:
                    # Get visible elements only
                    elements = await self.page.locator(selector + ':visible').all()
                    processed = 0
                    
                    for element in elements:
                        if processed >= limit or total_found >= 1000:
                            break
                            
                        try:
                            # Use position for deduplication
                            bbox = await element.bounding_box()
                            if not bbox:
                                continue
                                
                            pos_key = f"{int(bbox['x'])}_{int(bbox['y'])}"
                            if pos_key in seen_positions:
                                continue
                            seen_positions.add(pos_key)
                            
                            # Extract element info and cache it
                            info = await self.extract_element_info_fast(element, prefix)
                            if info and len(info.strip()) > 3:
                                # Cache the mapping: description -> element
                                self.element_cache[info] = element
                                texts.append(info)
                                processed += 1
                                total_found += 1
                                
                        except Exception:
                            continue
                            
                except Exception:
                    continue
            
            print(f"Found and cached {len(texts)} clickable elements")
            return texts
            
        except Exception as e:
            print(f"Error extracting clickable elements: {e}")
            return texts

    async def extract_element_info_fast(self, element, prefix: str) -> str:
        """Fast element info extraction"""
        try:
            data = await element.evaluate('''
                el => ({
                    tag: el.tagName.toLowerCase(),
                    text: (el.textContent || '').trim().substring(0, 50),
                    placeholder: el.placeholder || '',
                    ariaLabel: el.getAttribute('aria-label') || '',
                    title: el.title || '',
                    type: el.type || '',
                    href: el.href || ''
                })
            ''')
            
            # Build description based on element type
            tag = data['tag']
            text = data['text']
            
            if tag in ['input', 'textarea', 'select']:
                desc = data['placeholder'] or data['ariaLabel'] or text or f"{data['type'] or tag} field"
                return f"INPUT[{(data['type'] or tag).upper()}]: {desc}"
                
            elif tag == 'button':
                desc = text or data['ariaLabel'] or data['title'] or 'button'
                return f"BUTTON: {desc}"
                
            elif tag == 'a':
                desc = text or data['ariaLabel'] or data['title'] or data['href']
                return f"LINK: {desc}"
                
            else:
                desc = text or data['ariaLabel'] or data['title']
                return f"{prefix}: {desc}" if desc else None
                
        except Exception:
            return None

    async def _try_gemini_page_analysis(self, target: str, context: str, timeout: int) -> Optional[Locator]:
        """Final attempt: Full page analysis with Gemini"""
        try:
            # Get all interactive elements
            interactive_elements = await self._get_all_interactive_elements()
            
            prompt = f"""FINAL ATTEMPT: I need to find an element and all other methods failed.
TARGET: {target}
CONTEXT: {context}
PAGE URL: {self.page.url}
INTERACTIVE ELEMENTS ON PAGE:
{interactive_elements[:2000]}
Please analyze this like a human would:
1. What is the user trying to accomplish?
2. What type of element would serve this purpose?
3. Where would it logically be positioned?
4. What would be the most reliable way to identify it?
Provide 3 final selector attempts, using different strategies:
1. Most specific selector possible
2. Most general selector that would work
3. Alternative approach (text, aria-label, etc.)
Format as: strategy_name:selector
"""
            
            response = self.gemini_client.client.models.generate_content(
                model=self.gemini_client.model_name,
                contents=prompt
            )
            
            final_attempts = response.text.strip().split('\n')
            
            for attempt in final_attempts[:3]:
                if ':' in attempt:
                    strategy, selector = attempt.split(':', 1)
                    selector = selector.strip().strip('`"\'')
                    
                    try:
                        element = self.page.locator(selector).first
                        await element.wait_for(state='visible', timeout=timeout // 3)
                        print(f"✅ Found with final Gemini analysis ({strategy}): {selector}")
                        return element
                    except:
                        continue
                        
        except Exception as e:
            print(f"⚠️  Final Gemini page analysis failed: {e}")
            
        return None
    
    async def _get_all_interactive_elements(self) -> str:
        """Get all interactive elements for final analysis"""
        try:
            interactive_info = []
            
            # Get all clickable/interactive elements
            elements = await self.page.locator('input, button, select, textarea, a, [role="button"], [onclick], [data-testid]').all()
            
            for element in elements[:20]:  # Increased from 15 to 20
                try:
                    tag_name = await element.evaluate('el => el.tagName.toLowerCase()')
                    text = await element.text_content() or ""
                    
                    # Get key attributes
                    attrs = await element.evaluate('''el => ({
                        id: el.id,
                        className: el.className,
                        name: el.name,
                        type: el.type,
                        placeholder: el.placeholder,
                        ariaLabel: el.getAttribute('aria-label'),
                        title: el.title,
                        value: el.value,
                        href: el.href
                    })''')
                    
                    # Format element info
                    attr_parts = []
                    for key, value in attrs.items():
                        if value and str(value).strip():
                            attr_parts.append(f"{key}={value}")
                    
                    element_info = f"{tag_name}"
                    if attr_parts:
                        element_info += f" ({', '.join(attr_parts[:4])})"  # Show more attributes
                    if text.strip():
                        element_info += f" - Text: '{text.strip()[:50]}'"  # Longer text
                    
                    interactive_info.append(element_info)
                    
                except:
                    continue
            
            return "\n".join(interactive_info)
            
        except Exception as e:
            return f"Unable to get interactive elements: {e}"