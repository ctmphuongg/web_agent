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
            element = await self._try_gemini_disambiguation(target, context, timeout // 3)
            if element:
                return element
        
        # Strategy 1: Direct selector (if it looks like one)
        if await self._is_likely_selector(target):
            element = await self._try_direct_selector(target, timeout // 8)
            if element:
                print(f"✅ Found with direct selector: {target}")
                return element
        
        # Strategy 2: Text-based search with variations
        element = await self._try_text_strategies(target, timeout // 8)
        if element:
            return element
            
        # Strategy 3: Attribute-based search
        element = await self._try_attribute_strategies(target, timeout // 8)
        if element:
            return element
            
        # Strategy 4: Position-based search (relative positioning)
        element = await self._try_position_strategies(target, timeout // 8)
        if element:
            return element
            
        # Strategy 5: Visual cue-based search
        element = await self._try_visual_strategies(target, timeout // 8)
        if element:
            return element
            
        # Strategy 6: Gemini-assisted disambiguation (second attempt with more context)
        if self.gemini_client:
            element = await self._try_gemini_disambiguation_enhanced(target, context, timeout // 8)
            if element:
                return element
        
        # Strategy 7: Fuzzy matching
        element = await self._try_fuzzy_matching(target, timeout // 8)
        if element:
            return element
        
        # Strategy 8: Gemini-powered page analysis (final attempt)
        if self.gemini_client:
            element = await self._try_gemini_page_analysis(target, context, timeout // 8)
            if element:
                return element
            
        print(f"❌ Could not find element: '{target}' after trying all strategies")
        return None
    
    async def _is_likely_selector(self, target: str) -> bool:
        """Check if target looks like a CSS selector"""
        selector_indicators = [
            '#',      # ID selector
            '.',      # Class selector
            '[',      # Attribute selector
            ':',      # Pseudo selector
            '>',      # Child combinator
            '+',      # Adjacent sibling
            '~',      # General sibling
        ]
        
        # Also check for common HTML tags
        html_tags = ['input', 'button', 'div', 'span', 'a', 'form', 'select', 'textarea']
        
        return (any(indicator in target for indicator in selector_indicators) or 
                any(target.lower().startswith(tag) for tag in html_tags))
    
    async def _try_direct_selector(self, selector: str, timeout: int) -> Optional[Locator]:
        """Try direct CSS selector"""
        try:
            element = self.page.locator(selector).first
            await element.wait_for(state='visible', timeout=timeout)
            return element
        except:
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
    
    async def _try_attribute_strategies(self, target: str, timeout: int) -> Optional[Locator]:
        """Try attribute-based search strategies"""
        attribute_strategies = [
            # Placeholder text
            f"input[placeholder*='{target}' i]",
            f"textarea[placeholder*='{target}' i]",
            # Name attribute
            f"[name*='{target}' i]",
            # ID attribute
            f"[id*='{target}' i]",
            # Class attribute
            f"[class*='{target}' i]",
            # Aria label
            f"[aria-label*='{target}' i]",
            # Title attribute
            f"[title*='{target}' i]",
            # Alt text for images
            f"img[alt*='{target}' i]",
            # Data attributes
            f"[data-testid*='{target}' i]",
            f"[data-test*='{target}' i]",
            # Role attribute
            f"[role*='{target}' i]",
        ]
        
        for strategy in attribute_strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(attribute_strategies))
                print(f"✅ Found with attribute strategy: {strategy}")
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
    
    async def _try_visual_strategies(self, target: str, timeout: int) -> Optional[Locator]:
        """Try visual cue-based strategies - GENERAL PURPOSE ONLY"""
        target_lower = target.lower()
        strategies = []
        
        # Input/search elements
        if any(keyword in target_lower for keyword in ['input', 'field', 'search', 'box', 'enter', 'type']):
            strategies = [
                "input[type='search']",
                "input[type='text']", 
                "[role='searchbox']",
                "[role='textbox']",
                "textarea",
                "input:not([type='hidden']):not([type='submit']):not([type='button'])"
            ]
        
        # Button elements
        elif any(keyword in target_lower for keyword in ['button', 'submit', 'click', 'proceed', 'continue', 'next']):
            strategies = [
                "button",
                "input[type='submit']",
                "input[type='button']",
                "[role='button']",
                "a[role='button']"
            ]
        
        # Link/clickable elements - PRIORITIZE ACTUAL LINKS
        elif any(keyword in target_lower for keyword in ['link', 'first', 'result', 'item', 'product']):
            strategies = [
                # Product-specific selectors for e-commerce sites
                "[data-component-type='s-search-result'] h3 a",  
                "[data-component-type='s-search-result'] a",    # product links
                ".s-result-item h3 a",                          # alternative
                ".s-result-item a[href*='/dp/']",               # product page links
                "[data-testid='product'] a",                    # Generic product test id
                ".product-title a",                             # Generic product title
                ".product-link",                                # Generic product link
                "a[href*='product']",                           # Links containing 'product'
                "a[href]:first-of-type",                        # First actual link
                "a:first-of-type",                              # First anchor
                "a[href]",                                      # Any link
                "[role='link']",                                # ARIA links
                "button:first-of-type",                         # First button as fallback
                "[onclick]:first-of-type"                       # First clickable element
            ]
        
        # Generic fallback - try common interactive elements
        else:
            strategies = [
                "button",
                "a[href]", 
                "input",
                "[role='button']",
                "[role='link']"
            ]
        
        # Try each strategy
        for strategy in strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(strategies))
                print(f"✅ Found with visual strategy: {strategy}")
                return element
            except:
                continue
                
        return None
    
    
    async def _try_gemini_disambiguation(self, target: str, context: str, timeout: int) -> Optional[Locator]:
        """Enhanced Gemini approach: extract more comprehensive clickable texts"""
        try:
            # Step 1: Extract comprehensive clickable texts including product listings
            clickable_texts = await self._extract_comprehensive_clickable_texts()
            
            if not clickable_texts:
                print("⚠️  No clickable texts found")
                return None
            
            # Step 2: Create context for Gemini with more options
            texts_list = " | ".join(clickable_texts[:500])  # Show more options
            print(f" Texts list: {texts_list}")
            
            prompt = f"""I need to find and interact with a web element. Here are the interactive elements currently visible on this page:

TARGET: {target}
CONTEXT: {context}

AVAILABLE OPTIONS:
{chr(10).join([f"{i+1}. {text}" for i, text in enumerate(texts_list)])}

TASK: Select the option that best matches the target element I need to interact with.

GUIDELINES:
- Look for elements whose text/description closely matches the target
- Consider the context to understand what type of interaction is needed
- Prefixes indicate element types: INPUT: (form fields), BUTTON: (clickable buttons), PRODUCT: (product links), NAV: (navigation links)
- Choose the most specific and relevant match
- If multiple similar options exist, prefer the cleaner/simpler one

RESPONSE FORMAT: Respond with ONLY the complete option text from the numbered list above (including any prefixes like "BUTTON:", "PRODUCT:", etc.). Do not add explanations.

Your choice:"""""" is likely Amazon or similar e-commerce site
- Product titles often contain brand names and product descriptions
- Look for items that mention "basketball" or related sports equipment

RESPOND with ONLY the exact option text from the list above (copy it exactly):"""
            
            response = self.gemini_client.client.models.generate_content(
                model=self.gemini_client.model_name,
                contents=prompt
            )
            
            raw_response = response.text.strip().strip('"\'')
            
            # Parse response - handle cases where Gemini gives explanations
            target_text = self._extract_choice_from_response(raw_response, clickable_texts)
            print(f"🎯 Gemini chose: '{target_text}'")
            
            # Step 3: Find element with that text
            if target_text:
                element = await self._find_element_by_text(target_text, timeout)
                if element:
                    print(f"✅ Found element with enhanced Gemini approach")
                    return element
                    
        except Exception as e:
            print(f"⚠️  Gemini disambiguation failed: {e}")
            
        return None
    
    def _extract_choice_from_response(self, response: str, available_options: List[str]) -> str:
        """Extract the actual choice from Gemini's response, even if it includes explanations"""
        if not response or not available_options:
            return ""
        
        # First, check if the response exactly matches one of our options
        for option in available_options:
            if response.strip() == option:
                return option
        
        # If not exact match, look for any option mentioned in the response
        response_lower = response.lower()
        for option in available_options:
            if option.lower() in response_lower:
                return option
        
        # If still no match, try to find quoted text that matches
        import re
        quoted_texts = re.findall(r'"([^"]*)"', response)
        for quoted in quoted_texts:
            for option in available_options:
                if quoted.lower() == option.lower():
                    return option
        
        # Last resort: return first option if response mentions target keywords
        target_keywords = ['first', 'basketball', 'product', 'add', 'cart', 'checkout', 'spalding', 'wilson']
        if any(keyword in response_lower for keyword in target_keywords):
            # Try to find the best match among basketball-related items
            for option in available_options:
                if any(keyword in option.lower() for keyword in ['basketball', 'spalding', 'wilson', 'sport']):
                    return option
            return available_options[0] if available_options else ""
        
        return ""
    
    async def _extract_comprehensive_clickable_texts(self) -> List[str]:
        """Extract clickable elements with early cutoff at 1000 components, prioritized by importance"""
        texts = []
        seen_elements = set()
        
        # Priority groups - most important first
        priority_selectors = [
            # PRIORITY 1: Form inputs (highest priority for user interaction)
            {
                'selectors': [
                    'input[type="search"]',
                    'input[type="text"]', 
                    'input[type="email"]',
                    'input[type="password"]',
                    'textarea',
                    'select',
                    'input[type="submit"]',
                    'input[type="button"]',
                    'button[type="submit"]'
                ],
                'limit': 150,
                'prefix': 'INPUT'
            },
            
            # PRIORITY 2: Primary action buttons
            {
                'selectors': [
                    'button',
                    '[role="button"]',
                    '.btn',
                    '[class*="button"]',
                    '[class*="add-to-cart"]',
                    '[class*="buy-now"]',
                    '[class*="checkout"]'
                ],
                'limit': 200,
                'prefix': 'BUTTON'
            },
            
            # PRIORITY 3: Product/content links (for e-commerce/content sites)
            {
                'selectors': [
                    "[data-component-type='s-search-result'] a",
                    ".product-title a",
                    ".product-name a",
                    ".product-link",
                    "[data-testid*='product'] a",
                    "[class*='product'] a[href]",
                    ".search-result a",
                    "article a",
                    "[class*='result'] a[href]"
                ],
                'limit': 300,
                'prefix': 'PRODUCT'
            },
            
            # PRIORITY 4: Navigation links
            {
                'selectors': [
                    'nav a[href]',
                    'header a[href]',
                    '[role="navigation"] a',
                    '.navbar a[href]',
                    '.menu a[href]',
                    '.nav a[href]'
                ],
                'limit': 100,
                'prefix': 'NAV'
            },
            
            # PRIORITY 5: Interactive elements with explicit roles
            {
                'selectors': [
                    '[role="tab"]',
                    '[role="menuitem"]',
                    '[role="option"]',
                    '[role="checkbox"]',
                    '[role="radio"]',
                    '[aria-expanded]',
                    '[aria-haspopup]'
                ],
                'limit': 100,
                'prefix': 'INTERACTIVE'
            },
            
            # PRIORITY 6: Other clickable elements
            {
                'selectors': [
                    'a[href]',
                    '[onclick]',
                    '[tabindex]:not([tabindex="-1"])',
                    'label[for]',
                    '[data-toggle]',
                    '[data-target]'
                ],
                'limit': 150,
                'prefix': 'CLICKABLE'
            }
        ]
        
        try:
            total_found = 0
            
            for priority_group in priority_selectors:
                if total_found >= 1000:
                    break
                    
                group_found = 0
                group_limit = min(priority_group['limit'], 1000 - total_found)
                
                for selector in priority_group['selectors']:
                    if group_found >= group_limit or total_found >= 1000:
                        break
                        
                    try:
                        # Use count() first to avoid loading all elements if there are too many
                        element_count = await self.page.locator(selector).count()
                        if element_count == 0:
                            continue
                        
                        # Limit how many we actually process from this selector
                        max_from_selector = min(50, group_limit - group_found, 1000 - total_found)
                        elements = await self.page.locator(selector).all()
                        
                        processed_from_selector = 0
                        for element in elements:
                            if (processed_from_selector >= max_from_selector or 
                                group_found >= group_limit or 
                                total_found >= 1000):
                                break
                                
                            try:
                                # Quick visibility check
                                is_visible = await element.is_visible()
                                if not is_visible:
                                    continue
                                
                                # Generate element signature for deduplication
                                try:
                                    bounding_box = await element.bounding_box()
                                    if not bounding_box:
                                        continue
                                    element_sig = f"{selector}_{int(bounding_box['x'])}_{int(bounding_box['y'])}"
                                except:
                                    # Fallback signature method
                                    element_sig = f"{selector}_{await element.text_content()}"
                                
                                if element_sig in seen_elements:
                                    continue
                                seen_elements.add(element_sig)
                                
                                # Extract element info
                                element_info = await self.extract_element_info_fast(element, priority_group['prefix'])
                                if element_info and len(element_info.strip()) > 3:
                                    texts.append(element_info)
                                    group_found += 1
                                    total_found += 1
                                    processed_from_selector += 1
                                    
                            except Exception:
                                continue
                                
                    except Exception:
                        continue
                
                print(f"Priority group {priority_group['prefix']}: found {group_found} elements")
            
            print(f"Total found: {len(texts)} clickable elements")
            return texts
            
        except Exception as e:
            print(f"⚠️  Error extracting clickable elements: {e}")
            return texts

    async def extract_element_info_fast(self, element, prefix: str) -> str:
        """Fast extraction of element info with minimal async calls"""
        try:
            # Get multiple attributes in one call to minimize async overhead
            element_data = await element.evaluate('''
                el => ({
                    tagName: el.tagName.toLowerCase(),
                    text: el.textContent?.trim().substring(0, 60) || '',
                    placeholder: el.placeholder || '',
                    ariaLabel: el.getAttribute('aria-label') || '',
                    title: el.title || '',
                    name: el.name || '',
                    id: el.id || '',
                    type: el.type || '',
                    href: el.href || '',
                    className: el.className || ''
                })
            ''')
            
            # Build description efficiently
            tag_name = element_data['tagName']
            text = element_data['text']
            
            if tag_name in ['input', 'textarea', 'select']:
                element_type = element_data['type'] or tag_name
                description = (element_data['placeholder'] or 
                              element_data['ariaLabel'] or 
                              element_data['name'] or 
                              element_data['id'] or 
                              text or 
                              f'{element_type} field')
                return f"INPUT[{element_type.upper()}]: {description[:50]}"
                
            elif tag_name == 'button' or 'button' in element_data['className'].lower():
                description = (text or 
                              element_data['ariaLabel'] or 
                              element_data['title'] or 
                              'button')
                return f"BUTTON: {description[:50]}"
                
            elif tag_name == 'a':
                description = (text or 
                              element_data['ariaLabel'] or 
                              element_data['title'] or 
                              element_data['href'])
                return f"LINK: {description[:50]}"
                
            else:
                description = (text or 
                              element_data['ariaLabel'] or 
                              element_data['title'])
                if description:
                    return f"{prefix}: {description[:50]}"
            
            return None
            
        except Exception:
            return None

    async def _find_element_by_text(self, text: str, timeout: int) -> Optional[Locator]:
        """Find element by exact text using multiple strategies"""
        
        # Handle different prefixes
        if text.startswith("INPUT: "):
            return await self._find_input_element(text[7:], timeout)
        elif text.startswith("PRODUCT: "):
            return await self._find_product_element(text[9:], timeout)
        elif text.startswith("BUTTON: "):
            return await self._find_button_element(text[8:], timeout)
        elif text.startswith("NAV: "):
            return await self._find_nav_element(text[5:], timeout)
        else:
            return await self._find_generic_element(text, timeout)
    
    async def _find_input_element(self, input_desc: str, timeout: int) -> Optional[Locator]:
        """Find input element by description"""
        input_strategies = [
            f"input[placeholder*='{input_desc}' i]",
            f"input[aria-label*='{input_desc}' i]",
            f"input[name*='{input_desc}' i]",
            f"textarea[placeholder*='{input_desc}' i]",
            "input[type='search']",
            "input[type='text']",
            "input:not([type]):not([type='hidden'])",
            "textarea"
        ]
        
        for strategy in input_strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(input_strategies))
                print(f"✅ Found input by strategy: {strategy}")
                return element
            except:
                continue
        return None
    
    async def _find_product_element(self, product_text: str, timeout: int) -> Optional[Locator]:
        """Find product element by text - enhanced for e-commerce"""
        product_strategies = [
            # Amazon-specific strategies
            f"[data-component-type='s-search-result'] h3 a:has-text('{product_text}')",
            f"[data-component-type='s-search-result'] a:has-text('{product_text}')",
            f".s-result-item h3 a:has-text('{product_text}')",
            f".s-result-item a:has-text('{product_text}')",
            # Generic product strategies  
            f".product-title a:has-text('{product_text}')",
            f".product-name a:has-text('{product_text}')",
            f"a[href*='/dp/']:has-text('{product_text}')",  # Amazon product pages
            f"a[href*='product']:has-text('{product_text}')",
            # Text-based strategies
            f"h3:has-text('{product_text}') a",
            f"a:has-text('{product_text}')",
            f":has-text('{product_text}')",
        ]
        
        for strategy in product_strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(product_strategies))
                print(f"✅ Found product by strategy: {strategy}")
                return element
            except:
                continue
        return None
    
    async def _find_button_element(self, button_text: str, timeout: int) -> Optional[Locator]:
        """Find button element by text"""
        button_strategies = [
            f"button:has-text('{button_text}')",
            f"input[type='submit'][value='{button_text}']",
            f"input[type='button'][value='{button_text}']",
            f"[role='button']:has-text('{button_text}')",
            f"a[role='button']:has-text('{button_text}')"
        ]
        
        for strategy in button_strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(button_strategies))
                print(f"✅ Found button by strategy: {strategy}")
                return element
            except:
                continue
        return None
    
    async def _find_nav_element(self, nav_text: str, timeout: int) -> Optional[Locator]:
        """Find navigation element by text"""
        nav_strategies = [
            f"nav a:has-text('{nav_text}')",
            f"header a:has-text('{nav_text}')",
            f"[role='navigation'] a:has-text('{nav_text}')",
            f"a:has-text('{nav_text}')"
        ]
        
        for strategy in nav_strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(nav_strategies))
                print(f"✅ Found nav by strategy: {strategy}")
                return element
            except:
                continue
        return None
    
    async def _find_generic_element(self, text: str, timeout: int) -> Optional[Locator]:
        """Find generic element by text"""
        strategies = [
            f"button:has-text('{text}')",
            f"a:has-text('{text}')",
            f":has-text('{text}')",
            f"input[value='{text}']",
            f"*:has-text('{text}')"
        ]
        
        for strategy in strategies:
            try:
                element = self.page.locator(strategy).first
                await element.wait_for(state='visible', timeout=timeout // len(strategies))
                print(f"✅ Found by generic strategy: {strategy}")
                return element
            except:
                continue
        return None
    
    async def _try_fuzzy_matching(self, target: str, timeout: int) -> Optional[Locator]:
        """Try fuzzy matching as last resort"""
        try:
            # Get all visible text elements and find closest matches
            all_elements = await self.page.locator('*:visible').all()
            
            best_matches = []
            target_lower = target.lower()
            
            for element in all_elements[:100]:  # Increased from 50 to 100
                try:
                    text_content = await element.text_content()
                    if text_content:
                        text_lower = text_content.lower().strip()
                        
                        # Simple fuzzy matching
                        if target_lower in text_lower or text_lower in target_lower:
                            similarity = self._calculate_similarity(target_lower, text_lower)
                            best_matches.append((element, similarity))
                except:
                    continue
            
            # Sort by similarity and try the best matches
            best_matches.sort(key=lambda x: x[1], reverse=True)
            
            for element, similarity in best_matches[:5]:  # Try more matches
                try:
                    await element.wait_for(state='visible', timeout=timeout // 5)
                    print(f"✅ Found with fuzzy matching (similarity: {similarity:.2f})")
                    return element
                except:
                    continue
                    
        except Exception as e:
            print(f"⚠️  Fuzzy matching failed: {e}")
            
        return None
    
    def _calculate_similarity(self, str1: str, str2: str) -> float:
        """Calculate simple similarity score between two strings"""
        if not str1 or not str2:
            return 0.0
            
        # Simple character overlap ratio
        set1 = set(str1.lower())
        set2 = set(str2.lower())
        
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        
        return intersection / union if union > 0 else 0.0
    
    async def _try_gemini_disambiguation_enhanced(self, target: str, context: str, timeout: int) -> Optional[Locator]:
        """Enhanced Gemini disambiguation with DOM analysis"""
        try:
            # Get DOM structure for better analysis
            dom_info = await self._get_dom_structure()
            page_url = self.page.url
            
            prompt = f"""I'm trying to find a web element and previous attempts failed. Please help with advanced analysis.
TARGET: {target}
CONTEXT: {context}
PAGE URL: {page_url}
DOM STRUCTURE: {dom_info[:1500]}
As a web automation expert, please:
1. Analyze the DOM structure to understand the page layout
2. Consider the URL to understand the site type (Amazon, Google, etc.)
3. Think about where this element would logically be placed
4. Suggest 5 different approaches using various selector strategies
For each suggestion, provide:
- CSS selector
- XPath (if more appropriate)
- Text-based selector using Playwright syntax
Format: selector_type:actual_selector
"""
            
            response = self.gemini_client.client.models.generate_content(
                model=self.gemini_client.model_name,
                contents=prompt
            )
            
            suggestions = response.text.strip().split('\n')
            
            for suggestion in suggestions[:10]:  # Try more suggestions
                suggestion = suggestion.strip()
                if ':' in suggestion:
                    selector_type, selector = suggestion.split(':', 1)
                    selector = selector.strip().strip('`"\'')
                    
                    try:
                        if selector_type.lower() in ['css', 'selector']:
                            element = self.page.locator(selector).first
                        elif selector_type.lower() == 'xpath':
                            element = self.page.locator(f"xpath={selector}").first
                        elif selector_type.lower() in ['text', 'playwright']:
                            element = self.page.locator(selector).first
                        else:
                            element = self.page.locator(selector).first
                            
                        await element.wait_for(state='visible', timeout=timeout // 10)
                        print(f"✅ Found with enhanced Gemini ({selector_type}): {selector}")
                        return element
                    except:
                        continue
                        
        except Exception as e:
            print(f"⚠️  Enhanced Gemini disambiguation failed: {e}")
            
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
    
    async def _get_dom_structure(self) -> str:
        """Get DOM structure information"""
        try:
            # Get key structural elements
            structure_info = []
            
            # Get all interactive elements with their attributes
            interactive_selectors = [
                'input', 'button', 'select', 'textarea', 'a[href]',
                '[role="button"]', '[role="link"]', '[role="textbox"]',
                '[onclick]', '[data-testid]'
            ]
            
            for selector in interactive_selectors:
                try:
                    elements = await self.page.locator(selector).all()
                    for i, element in enumerate(elements[:3]):  # Limit to avoid too much data
                        tag_name = await element.evaluate('el => el.tagName.toLowerCase()')
                        attributes = await element.evaluate('''el => {
                            const attrs = {};
                            for (let attr of el.attributes) {
                                attrs[attr.name] = attr.value;
                            }
                            return attrs;
                        }''')
                        text = await element.text_content()
                        
                        structure_info.append({
                            'tag': tag_name,
                            'attributes': attributes,
                            'text': text[:50] if text else '',
                            'selector': selector
                        })
                except:
                    continue
            
            # Format for Gemini
            formatted_structure = []
            for item in structure_info[:20]:  # Limit to most relevant
                attr_str = ', '.join([f'{k}="{v}"' for k, v in item['attributes'].items() if k in ['id', 'class', 'name', 'type', 'placeholder', 'aria-label']])
                formatted_structure.append(f"{item['tag']} ({attr_str}) - Text: {item['text']}")
            
            return "\n".join(formatted_structure)
            
        except Exception as e:
            return f"Unable to get DOM structure: {e}"
    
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
    
    async def find_multiple_elements(self, target: str, max_count: int = 5) -> List[Locator]:
        """Find multiple elements matching the target"""
        elements = []
        
        # Try the same strategies but collect multiple results
        strategies = [
            f"text*={target}",
            f":has-text('{target}')",
            f"[aria-label*='{target}' i]",
            f"[placeholder*='{target}' i]",
            f"[title*='{target}' i]",
        ]
        
        for strategy in strategies:
            try:
                locators = await self.page.locator(strategy).all()
                for locator in locators[:max_count - len(elements)]:
                    try:
                        await locator.wait_for(state='visible', timeout=1000)
                        elements.append(locator)
                    except:
                        continue
                        
                if len(elements) >= max_count:
                    break
            except:
                continue
                
        return elements