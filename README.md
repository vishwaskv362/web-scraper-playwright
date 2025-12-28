# Web Scraper MCP

An MCP server that gives AI assistants the ability to scrape websites, take screenshots, and interact with web pages using Playwright.

## What This Does

```mermaid
flowchart LR
    subgraph MCP["MCP Server"]
        A[Claude/AI] -->|"scrape_page(url)"| B[Browser]
        B --> C[Screenshot]
        B --> D[Extract Data]
    end
    C --> E[PNG File]
    D --> F[JSON File]
```

**As MCP:** Claude can directly scrape websites by calling tools
**As CLI:** You can manually run scrapes from terminal

---

## Quick Setup

### 1. Install Browser (One-time)

```bash
cd /Users/vishwas/Documents/projects/web-scraper-playwright
uv run playwright install chromium
```

### 2. Add to Claude Code

```bash
claude mcp add web-scraper -s user -- uv run --directory /Users/vishwas/Documents/projects/web-scraper-playwright python server.py
```

### 3. Verify

```bash
claude mcp list
```

---

## Available Tools

| Tool | Description |
|------|-------------|
| `scrape_page` | Full scrape: navigate + screenshot + extract data |
| `navigate` | Go to a URL |
| `screenshot` | Capture current page or specific element |
| `extract_data` | Get page title, links, images, text, meta tags |
| `click` | Click an element |
| `fill` | Type into an input field |
| `get_text` | Get text from an element |
| `scroll` | Scroll up or down |
| `wait` | Wait for specified milliseconds |
| `wait_for_element` | Wait for an element to appear |
| `get_page_info` | Get current URL, title, viewport |
| `close_browser` | Close browser session |

---

## How It Works

```mermaid
sequenceDiagram
    participant User
    participant Claude
    participant MCP as MCP Server
    participant Browser

    User->>Claude: "Scrape example.com"
    Claude->>MCP: scrape_page("https://example.com")
    MCP->>Browser: Launch Chromium
    Browser->>Browser: Navigate to URL
    Browser->>Browser: Take screenshot
    Browser->>Browser: Extract data
    MCP-->>Claude: Files saved + summary
    Claude-->>User: "Done! Found 5 links..."
```

---

## Manual CLI Usage

For manual scraping without Claude:

```bash
# Basic
uv run python cli.py https://example.com

# See browser window
uv run python cli.py https://example.com --visible

# Custom output folder
uv run python cli.py https://example.com --output ./my_scrapes
```

---

## Output Structure

```
output/
├── screenshots/
│   └── example_com_20241228_120000.png
└── data/
    └── example_com_20241228_120000.json
```

**JSON contains:**
```json
{
  "url": "https://example.com",
  "title": "Example Domain",
  "meta": { "description": "..." },
  "headings": { "h1": ["Main Title"] },
  "links": [{ "text": "Link", "href": "..." }],
  "images": [{ "src": "...", "alt": "..." }],
  "text_content": "Full page text..."
}
```

---

## Example Prompts for Claude

Once MCP is added, try:

- "Scrape https://news.ycombinator.com and tell me the top stories"
- "Take a screenshot of https://github.com"
- "Go to https://example.com, click the 'More info' link, then screenshot"
- "Extract all links from https://wikipedia.org"

---

## Architecture

```mermaid
flowchart TB
    subgraph Client["Claude Code"]
        A[User Prompt]
        B[Claude AI]
    end

    subgraph Server["MCP Server"]
        C[FastMCP]
        D[Tool Handlers]
    end

    subgraph Playwright["Browser Engine"]
        E[Chromium]
        F[Page Context]
    end

    subgraph Output["Files"]
        G[Screenshots]
        H[JSON Data]
    end

    A --> B
    B <-->|MCP Protocol| C
    C --> D
    D --> E
    E --> F
    F --> G
    F --> H
```

---

## Key Concepts

### What is MCP?

Model Context Protocol - a way for AI assistants to use external tools.

```mermaid
flowchart LR
    A[AI Assistant] <-->|MCP| B[Tool Server]
    B --> C[Do Things]
```

### What is Playwright?

A browser automation library that can:
- Control real browsers (Chromium, Firefox, WebKit)
- Navigate pages, click, type, scroll
- Take screenshots
- Run JavaScript
- Handle modern JS-heavy sites

### Headless vs Visible

| Mode | Description |
|------|-------------|
| Headless (default) | Browser runs invisibly, faster |
| Visible (`--visible`) | See browser window, good for debugging |

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "Browser not found" | Run `uv run playwright install chromium` |
| MCP not connecting | Check path in `claude mcp list` |
| Page not loading | Some sites block scrapers |
| Element not found | Verify CSS selector in browser DevTools |

---

## Project Files

```
web-scraper-playwright/
├── server.py     # MCP server (tools)
├── cli.py        # Manual CLI
├── output/
│   ├── screenshots/
│   └── data/
└── pyproject.toml
```

---

## Important Notes

1. **Respect websites** - Don't overload with requests
2. **Check robots.txt** - Some sites prohibit scraping
3. **Legal** - Ensure you have permission to scrape
