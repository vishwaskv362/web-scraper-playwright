"""
Web Scraper MCP Server

An MCP server that provides browser automation tools using Playwright.
Enables AI assistants to scrape websites, take screenshots, and interact with pages.
"""

import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP
from playwright.async_api import async_playwright, Browser, Page, Playwright


# Initialize MCP server
mcp = FastMCP("web-scraper")

# Global state for browser session
_playwright: Optional[Playwright] = None
_browser: Optional[Browser] = None
_page: Optional[Page] = None

# Output directory
OUTPUT_DIR = Path(__file__).parent / "output"
SCREENSHOTS_DIR = OUTPUT_DIR / "screenshots"
DATA_DIR = OUTPUT_DIR / "data"


def _ensure_dirs():
    """Ensure output directories exist."""
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _url_to_filename(url: str) -> str:
    """Convert a URL to a safe filename."""
    name = url.replace("https://", "").replace("http://", "").replace("www.", "")
    for char in ["://", "/", "?", "&", "=", ".", ":"]:
        name = name.replace(char, "_")
    return name[:50]


async def _ensure_browser() -> Page:
    """Ensure browser is running and return the page."""
    global _playwright, _browser, _page

    if _page is None:
        _playwright = await async_playwright().start()
        _browser = await _playwright.chromium.launch(headless=True)
        _page = await _browser.new_page(viewport={"width": 1280, "height": 720})
        await _page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

    return _page


async def _close_browser():
    """Close browser and cleanup."""
    global _playwright, _browser, _page

    if _browser:
        await _browser.close()
    if _playwright:
        await _playwright.stop()

    _playwright = None
    _browser = None
    _page = None


@mcp.tool()
async def navigate(url: str, wait_until: str = "networkidle") -> str:
    """
    Navigate to a URL in the browser.

    Args:
        url: The website URL to navigate to
        wait_until: When to consider navigation done - "load", "domcontentloaded", or "networkidle"

    Returns:
        Confirmation message with page title
    """
    page = await _ensure_browser()
    await page.goto(url, wait_until=wait_until)
    title = await page.title()
    return f"Navigated to: {url}\nPage title: {title}"


@mcp.tool()
async def screenshot(
    filename: Optional[str] = None,
    full_page: bool = True,
    selector: Optional[str] = None
) -> str:
    """
    Take a screenshot of the current page or a specific element.

    Args:
        filename: Optional custom filename (without extension). Auto-generated if not provided.
        full_page: If True, capture entire scrollable page. Ignored if selector is provided.
        selector: CSS selector to screenshot a specific element instead of full page.

    Returns:
        Path to the saved screenshot
    """
    page = await _ensure_browser()
    _ensure_dirs()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    current_url = page.url

    if filename:
        safe_name = filename
    else:
        safe_name = f"{_url_to_filename(current_url)}_{timestamp}"

    screenshot_path = SCREENSHOTS_DIR / f"{safe_name}.png"

    if selector:
        element = page.locator(selector)
        await element.screenshot(path=str(screenshot_path))
    else:
        await page.screenshot(path=str(screenshot_path), full_page=full_page)

    return f"Screenshot saved: {screenshot_path}"


@mcp.tool()
async def extract_data(save_to_file: bool = True) -> str:
    """
    Extract data from the current page including title, meta tags, headings, links, images, and text.

    Args:
        save_to_file: If True, saves extracted data to a JSON file

    Returns:
        JSON string with all extracted data
    """
    page = await _ensure_browser()
    _ensure_dirs()

    current_url = page.url
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Extract data using JavaScript
    data = await page.evaluate("""() => {
        const data = {
            url: window.location.href,
            title: document.title,
            meta: {},
            headings: {},
            links: [],
            images: [],
            text_content: ""
        };

        // Meta tags
        document.querySelectorAll('meta').forEach(meta => {
            const name = meta.getAttribute('name') || meta.getAttribute('property');
            const content = meta.getAttribute('content');
            if (name && content) data.meta[name] = content;
        });

        // Headings
        for (let i = 1; i <= 6; i++) {
            const headings = Array.from(document.querySelectorAll(`h${i}`))
                .map(h => h.innerText.trim())
                .filter(t => t);
            if (headings.length) data.headings[`h${i}`] = headings;
        }

        // Links (first 100)
        Array.from(document.querySelectorAll('a[href]')).slice(0, 100).forEach(a => {
            const href = a.getAttribute('href');
            const text = a.innerText.trim();
            if (href && !href.startsWith('#')) {
                data.links.push({ text: text.slice(0, 100), href });
            }
        });

        // Images (first 50)
        Array.from(document.querySelectorAll('img')).slice(0, 50).forEach(img => {
            const src = img.getAttribute('src');
            const alt = img.getAttribute('alt') || '';
            if (src) data.images.push({ src, alt: alt.slice(0, 200) });
        });

        // Text content
        const contentEl = document.querySelector('main') ||
                         document.querySelector('article') ||
                         document.querySelector('#content') ||
                         document.querySelector('.content') ||
                         document.body;
        data.text_content = contentEl.innerText.replace(/\\s+/g, ' ').trim().slice(0, 10000);

        return data;
    }""")

    data["scraped_at"] = timestamp

    if save_to_file:
        safe_name = _url_to_filename(current_url)
        data_path = DATA_DIR / f"{safe_name}_{timestamp}.json"
        with open(data_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return f"Data extracted and saved to: {data_path}\n\n{json.dumps(data, indent=2)}"

    return json.dumps(data, indent=2)


@mcp.tool()
async def scrape_page(
    url: str,
    wait_until: str = "networkidle",
    full_page_screenshot: bool = True
) -> str:
    """
    Complete scrape: navigate to URL, take screenshot, and extract all data.

    Args:
        url: The website URL to scrape
        wait_until: When to consider page loaded - "load", "domcontentloaded", or "networkidle"
        full_page_screenshot: If True, capture entire scrollable page

    Returns:
        Summary of scraping results with file paths
    """
    page = await _ensure_browser()
    _ensure_dirs()

    # Navigate
    await page.goto(url, wait_until=wait_until)
    title = await page.title()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = _url_to_filename(url)

    # Screenshot
    screenshot_path = SCREENSHOTS_DIR / f"{safe_name}_{timestamp}.png"
    await page.screenshot(path=str(screenshot_path), full_page=full_page_screenshot)

    # Extract data
    data = await page.evaluate("""() => {
        const data = {
            url: window.location.href,
            title: document.title,
            meta: {},
            headings: {},
            links: [],
            images: [],
            text_content: ""
        };

        document.querySelectorAll('meta').forEach(meta => {
            const name = meta.getAttribute('name') || meta.getAttribute('property');
            const content = meta.getAttribute('content');
            if (name && content) data.meta[name] = content;
        });

        for (let i = 1; i <= 6; i++) {
            const headings = Array.from(document.querySelectorAll(`h${i}`))
                .map(h => h.innerText.trim())
                .filter(t => t);
            if (headings.length) data.headings[`h${i}`] = headings;
        }

        Array.from(document.querySelectorAll('a[href]')).slice(0, 100).forEach(a => {
            const href = a.getAttribute('href');
            const text = a.innerText.trim();
            if (href && !href.startsWith('#')) {
                data.links.push({ text: text.slice(0, 100), href });
            }
        });

        Array.from(document.querySelectorAll('img')).slice(0, 50).forEach(img => {
            const src = img.getAttribute('src');
            const alt = img.getAttribute('alt') || '';
            if (src) data.images.push({ src, alt: alt.slice(0, 200) });
        });

        const contentEl = document.querySelector('main') ||
                         document.querySelector('article') ||
                         document.querySelector('#content') ||
                         document.querySelector('.content') ||
                         document.body;
        data.text_content = contentEl.innerText.replace(/\\s+/g, ' ').trim().slice(0, 10000);

        return data;
    }""")

    data["scraped_at"] = timestamp

    # Save data
    data_path = DATA_DIR / f"{safe_name}_{timestamp}.json"
    with open(data_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    # Summary
    summary = f"""Scraping complete!

URL: {url}
Title: {title}

Files saved:
- Screenshot: {screenshot_path}
- Data: {data_path}

Extracted:
- Links: {len(data['links'])}
- Images: {len(data['images'])}
- Headings: {sum(len(h) for h in data['headings'].values())}
- Text length: {len(data['text_content'])} chars"""

    return summary


@mcp.tool()
async def click(selector: str) -> str:
    """
    Click an element on the page.

    Args:
        selector: CSS selector for the element to click (e.g., "button.submit", "#login")

    Returns:
        Confirmation message
    """
    page = await _ensure_browser()
    await page.click(selector)
    return f"Clicked element: {selector}"


@mcp.tool()
async def fill(selector: str, text: str) -> str:
    """
    Fill a text input field.

    Args:
        selector: CSS selector for the input field
        text: Text to enter into the field

    Returns:
        Confirmation message
    """
    page = await _ensure_browser()
    await page.fill(selector, text)
    return f"Filled '{selector}' with text"


@mcp.tool()
async def get_text(selector: str) -> str:
    """
    Get text content from a specific element.

    Args:
        selector: CSS selector for the element

    Returns:
        Text content of the element
    """
    page = await _ensure_browser()
    element = page.locator(selector)
    text = await element.inner_text()
    return text


@mcp.tool()
async def wait(milliseconds: int) -> str:
    """
    Wait for a specified duration. Useful for dynamic content.

    Args:
        milliseconds: Time to wait in milliseconds

    Returns:
        Confirmation message
    """
    page = await _ensure_browser()
    await page.wait_for_timeout(milliseconds)
    return f"Waited {milliseconds}ms"


@mcp.tool()
async def wait_for_element(selector: str, timeout: int = 30000) -> str:
    """
    Wait for an element to appear on the page.

    Args:
        selector: CSS selector for the element to wait for
        timeout: Maximum time to wait in milliseconds (default: 30000)

    Returns:
        Confirmation when element is found
    """
    page = await _ensure_browser()
    await page.wait_for_selector(selector, timeout=timeout)
    return f"Element found: {selector}"


@mcp.tool()
async def scroll(direction: str = "down", amount: int = 500) -> str:
    """
    Scroll the page.

    Args:
        direction: "up" or "down"
        amount: Pixels to scroll

    Returns:
        Confirmation message
    """
    page = await _ensure_browser()
    scroll_amount = amount if direction == "down" else -amount
    await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
    return f"Scrolled {direction} by {amount}px"


@mcp.tool()
async def get_page_info() -> str:
    """
    Get current page information including URL, title, and viewport.

    Returns:
        Current page details
    """
    page = await _ensure_browser()
    url = page.url
    title = await page.title()
    viewport = page.viewport_size

    return f"""Current Page Info:
URL: {url}
Title: {title}
Viewport: {viewport['width']}x{viewport['height']}"""


@mcp.tool()
async def close_browser() -> str:
    """
    Close the browser session and cleanup resources.

    Returns:
        Confirmation message
    """
    await _close_browser()
    return "Browser closed"


def main():
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
