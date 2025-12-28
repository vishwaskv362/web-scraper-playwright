"""
Manual CLI for the web scraper.

Usage:
    uv run python cli.py https://example.com
    uv run python cli.py https://example.com --visible
    uv run python cli.py https://example.com --output ./my_output
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright


def url_to_filename(url: str) -> str:
    """Convert a URL to a safe filename."""
    name = url.replace("https://", "").replace("http://", "").replace("www.", "")
    for char in ["://", "/", "?", "&", "=", ".", ":"]:
        name = name.replace(char, "_")
    return name[:50]


async def scrape(
    url: str,
    headless: bool = True,
    output_dir: str = "output",
    width: int = 1280,
    height: int = 720,
    full_page: bool = True
) -> dict:
    """Scrape a website: navigate, screenshot, and extract data."""

    output_path = Path(output_dir)
    screenshots_dir = output_path / "screenshots"
    data_dir = output_path / "data"
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page(viewport={"width": width, "height": height})

        await page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })

        print(f"Navigating to: {url}")
        await page.goto(url, wait_until="networkidle")

        title = await page.title()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = url_to_filename(url)

        # Screenshot
        screenshot_path = screenshots_dir / f"{safe_name}_{timestamp}.png"
        await page.screenshot(path=str(screenshot_path), full_page=full_page)
        print(f"Screenshot saved: {screenshot_path}")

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
        data_path = data_dir / f"{safe_name}_{timestamp}.json"
        with open(data_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Data saved: {data_path}")

        await browser.close()

        return {
            "title": title,
            "screenshot": str(screenshot_path),
            "data_file": str(data_path),
            "data": data
        }


def main():
    parser = argparse.ArgumentParser(
        description="Scrape a website: take screenshots and extract data.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s https://example.com
  %(prog)s https://news.ycombinator.com --visible
  %(prog)s https://github.com --output ./my_scrapes
        """
    )

    parser.add_argument("url", help="The URL to scrape")
    parser.add_argument("--visible", "-v", action="store_true",
                        help="Show the browser window (default: hidden)")
    parser.add_argument("--output", "-o", default="output",
                        help="Output directory (default: output)")
    parser.add_argument("--width", type=int, default=1280,
                        help="Browser viewport width (default: 1280)")
    parser.add_argument("--height", type=int, default=720,
                        help="Browser viewport height (default: 720)")
    parser.add_argument("--no-full-page", action="store_true",
                        help="Only capture visible area, not full scrollable page")

    args = parser.parse_args()

    print(f"\n{'='*60}")
    print("Web Scraper")
    print(f"{'='*60}")
    print(f"URL: {args.url}")
    print(f"Output: {args.output}")
    print(f"Headless: {not args.visible}")
    print(f"{'='*60}\n")

    try:
        result = asyncio.run(scrape(
            url=args.url,
            headless=not args.visible,
            output_dir=args.output,
            width=args.width,
            height=args.height,
            full_page=not args.no_full_page
        ))

        print(f"\n{'='*60}")
        print("Summary")
        print(f"{'='*60}")
        print(f"Title: {result['title']}")
        print(f"Links: {len(result['data']['links'])}")
        print(f"Images: {len(result['data']['images'])}")
        print(f"Headings: {sum(len(h) for h in result['data']['headings'].values())}")
        print(f"Text: {len(result['data']['text_content'])} chars")
        print(f"{'='*60}\n")
        print("Done!")

    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
