# ModHunter Architecture

ModHunter uses a dual-engine crawler layout that balances speed (pure HTTP) and resilience (real browser automation). Instead of relying on rigid, pre-defined parsing rules, it leverages an LLM as a real-time decision engine.

```
                  [ App Name Input ]
                          │
                          ▼
               [ Generate Search Dorks ] (via LLM)
                          │
                          ▼
            [ Query Search Engine (Searxng) ]
                          │
                          ▼
              [ Deduplicate Target URLs ]
                          │
                          ▼
               [ HTTP Crawling Engine ] ─────( Blocked / Needs JS )─────┐
              (Fast, TLS-impersonated)                                  │
                          │                                             ▼
                 ( Successful Fetch )                         [ Playwright Headless ]
                          │                                  (Launch Browser Worker)
                          ▼                                             │
             [ Clean DOM / Strip HTML ]                                 ▼
                          │                                     [ Wait / Render ]
                          ▼                                             │
             [ LLM Decision Engine ] <──────────────────────────────────┘
                          │
         ┌────────────────┴────────────────┐
         ▼                                 ▼
  [ Action: Extract ]             [ Action: Click ]
         │                                 │
         │                                 ▼
         │                        [ Click CSS Selector ]
         │                        (Loop up to 3 times)
         │                                 │
         └────────────────┬────────────────┘
                          │
                          ▼
               [ Verify & Output Results ]
```

## Core Components

### 1. Preprocessing & Clean DOM
Raw HTML can be extremely large, easily blowing past LLM token limits and increasing API cost. `clean_html_for_ai` strips scripts, styles, inline SVGs, and layout wrappers (headers/footers) while keeping tags and attributes essential for action routing (like class names, IDs, placeholders, and buttons).

### 2. LLM Decision Parser
The LLM serves as a semantic parser. It reads the cleaned HTML representation and decides:
- `extract`: The download target is visible; grab the URL.
- `click`: A button needs to be triggered. Returns a specific CSS selector.
- `need_js`: The page is waiting for dynamic timers or lazy content.
- `skip`: Page is irrelevant or cannot be bypassed.

### 3. Playwright Async Pool
When dynamic actions or clicks are needed, the request moves to the browser queue. The pipeline launches up to `MAX_BROWSER_CONTEXTS` concurrent Playwright workers to execute navigation and interaction rules, iterating until a target URL is resolved or the retry limit is hit.
