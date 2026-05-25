# Crawl - Web Crawler Tool

## Tech Stack
- Python 3.11+, async-first (asyncio)
- HTTP: httpx (async client, HTTP/2)
- HTML parsing: beautifulsoup4 + lxml
- JS rendering: playwright (optional dependency)
- Database: aiosqlite (SQLite with WAL mode)
- Config: pyyaml
- CLI: click
- UI: rich (progress, logging)

## Project Layout
```
src/crawl/          # Main package (PEP 621 src layout)
  engine/           # Crawler, scheduler, fetcher, robots
  extract/          # Link discovery, content, selectors, structured data, assets
  storage/          # SQLite database, file store, exporters
  net/              # URL utils, rate limiter, middleware
  utils/            # Logging, progress display
tests/              # pytest + pytest-asyncio
```

## Code Conventions
- Type hints required on all function signatures
- Formatter/linter: ruff (`ruff check` + `ruff format`)
- Tests: pytest with pytest-asyncio for async tests
- All I/O must be async (httpx, aiosqlite, aiofiles)
- No comments unless explaining WHY (not WHAT)
- Dataclasses for data models, Protocol for interfaces

## Commands
- Install: `pip install -e ".[dev,browser]"`
- Run: `crawl run <URL>` or `crawl run --config crawl.yaml`
- Test: `pytest tests/`
- Lint: `ruff check src/ tests/`
- Format: `ruff format src/ tests/`

## Architecture
Async pipeline: Seeds → Scheduler → Worker Pool → Fetcher → Extractors → Storage
- CrawlEngine orchestrates the pipeline with asyncio producer-consumer pattern
- Scheduler manages URL frontier (BFS/DFS), dedup, depth/domain boundaries
- Fetcher: HttpxFetcher (static) or PlaywrightFetcher (JS-rendered)
- Storage: SQLite for metadata + file system for raw data + exporters for JSON/CSV


Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

## Global Coding Rules

- Luôn đọc code hiện tại trước khi sửa.
- Trước khi sửa nhiều file, phải lập plan ngắn và liệt kê file dự kiến thay đổi.
- Không thay đổi behavior, API contract, database schema nếu không được yêu cầu rõ.
- Ưu tiên sửa nhỏ, an toàn, dễ review.
- Indentation dùng 4 spaces cho mỗi cấp, không dùng tab cứng, để code dễ nhìn và thống nhất.
- Không tạo abstraction quá sớm nếu logic chỉ dùng 1 lần.
- Không để file quá dài. Nếu file vượt 300-400 dòng, cần đề xuất tách.
- Không để function quá dài. Nếu function vượt 50-80 dòng, cần tách helper/hook/service.
- Không hardcode string/status nhiều nơi. Dùng constant, enum hoặc config.
- Không duplicate logic. Nếu lặp từ 2-3 lần trở lên, cân nhắc tách util/hook/component.
- Sau khi sửa, chạy typecheck/lint/build nếu project có script.
- Messages trong code dùng tiếng Việt (giữ nhất quán với codebase hiện tại).

---


**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.