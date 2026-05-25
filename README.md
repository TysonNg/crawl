# Crawl - Web Crawler Tool

Crawl la cong cu crawl website toan dien, ho tro ca static HTML va JavaScript-rendered (SPA).
Xay dung tren Python async, cho phep crawl nhanh, trich xuat du lieu linh hoat va luu tru da dang.

## Muc luc

- [Cai dat](#cai-dat)
- [Bat dau nhanh](#bat-dau-nhanh)
- [Cac lenh CLI](#cac-lenh-cli)
- [Che do Simple vs Advanced](#che-do-simple-vs-advanced)
- [Cau hinh YAML chi tiet](#cau-hinh-yaml-chi-tiet)
- [Trich xuat du lieu tuy chinh](#trich-xuat-du-lieu-tuy-chinh)
- [Crawl trang JavaScript (SPA)](#crawl-trang-javascript-spa)
- [Mirror website](#mirror-website)
- [Tiep tuc crawl da dung](#tiep-tuc-crawl-da-dung)
- [Xuat du lieu](#xuat-du-lieu)
- [Kien truc](#kien-truc)
- [Phat trien](#phat-trien)

---

## Cai dat

### Yeu cau

- Python 3.11 tro len

### Cai dat co ban

```bash
pip install -e .
```

### Cai dat day du (bao gom browser + dev tools)

```bash
pip install -e ".[dev,browser]"
playwright install chromium
```

---

## Bat dau nhanh

### Crawl mot website don gian

```bash
crawl run https://example.com
```

Lenh nay se:
- Crawl `https://example.com` voi do sau mac dinh la 3
- Chi crawl trong cung domain
- Ton trong robots.txt
- Gioi han 2 request/giay/domain
- Luu ket qua vao `./output/crawl_data.json` va `./output/crawl.db`

### Crawl voi cac tuy chon

```bash
# Crawl 2 cap do sau, toi da 500 trang, xuat JSON + CSV
crawl run https://example.com -d 2 -n 500 -f json,csv

# Crawl nhieu URL cung luc
crawl run https://site1.com https://site2.com -d 1

# Crawl nhanh hon voi 20 request dong thoi
crawl run https://example.com --concurrency 20 --rate-limit 5.0

# Crawl theo chieu sau (DFS thay vi BFS)
crawl run https://example.com --strategy dfs
```

---

## Cac lenh CLI

### `crawl run` - Bat dau crawl

```
crawl run [URL...] [OPTIONS]
```

| Option | Mac dinh | Mo ta |
|--------|----------|-------|
| `-c, --config PATH` | | File cau hinh YAML |
| `-d, --depth N` | 3 | Do sau crawl toi da (0 = chi trang goc) |
| `-n, --max-pages N` | 1000 | So trang toi da |
| `-o, --output DIR` | ./output | Thu muc xuat ket qua |
| `-f, --format FMT` | json | Dinh dang xuat: json, csv, jsonl (phay cach) |
| `--browser` | off | Bat Playwright de render JavaScript |
| `--mirror` | off | Tai toan bo website (HTML + assets) |
| `--rate-limit N` | 2.0 | So request/giay/domain |
| `--concurrency N` | 10 | So request dong thoi |
| `--user-agent TEXT` | CrawlBot/1.0 | Chuoi User-Agent |
| `--no-robots` | off | Bo qua robots.txt |
| `--strategy bfs\|dfs` | bfs | Chien luoc duyet: BFS (rong) hay DFS (sau) |
| `--resume ID` | | Tiep tuc crawl run truoc do |
| `--db PATH` | | Duong dan SQLite database |
| `-v, --verbose` | | Tang muc log (-v hoac -vv) |
| `-q, --quiet` | | Tat hien thi tien trinh |

### `crawl config` - Quan ly cau hinh

```bash
# Tao file cau hinh mau
crawl config init
crawl config init -o my-crawl.yaml

# Kiem tra file cau hinh
crawl config validate crawl.yaml
```

### `crawl status` - Xem lich su crawl

```bash
crawl status
crawl status --db ./my-data/crawl.db
```

Hien thi bang lich su cac lan crawl: ID, thoi gian, trang thai, so trang, so loi.

### `crawl export` - Xuat du lieu

```bash
# Xuat tat ca du lieu tu mot run
crawl export <run-id> -o data.json

# Xuat chi mot rule cu the sang CSV
crawl export <run-id> --rule product --format csv -o products.csv
```

---

## Che do Simple vs Advanced

### Simple mode

Chi can truyen URL truc tiep. Moi tuy chon deu co gia tri mac dinh hop ly:

```bash
crawl run https://example.com
crawl run https://example.com -d 5 -n 2000 --browser
```

### Advanced mode

Dung file YAML khi can cau hinh phuc tap (extraction rules, domain filtering, proxy...):

```bash
# Tao file cau hinh mau
crawl config init

# Sua file theo nhu cau
# ... (xem phan Cau hinh YAML chi tiet)

# Chay voi file cau hinh
crawl run --config crawl.yaml
```

**Luu y:** Khi dung `--config`, cac option CLI se bi bo qua. Tat ca cau hinh lay tu file YAML.

---

## Cau hinh YAML chi tiet

Tao file `crawl.yaml` bang lenh `crawl config init`, sau do chinh sua:

```yaml
# URL bat dau crawl
seeds:
  - "https://example.com"
  - "https://example.com/blog"

# Hanh vi crawl
crawl:
  max_depth: 3              # -1 = khong gioi han
  max_pages: 1000            # 0 = khong gioi han
  strategy: "bfs"            # "bfs" (theo chieu rong) hoac "dfs" (theo chieu sau)
  stay_on_domain: true       # Chi crawl trong cung domain
  allowed_domains:           # Domain phu duoc phep (VD: CDN)
    - "cdn.example.com"
  excluded_paths:            # Duong dan bo qua (glob pattern)
    - "/admin/*"
    - "/login"
    - "*.pdf"
  follow_redirects: true
  strip_query_params:        # Loai bo param truoc khi kiem tra trung lap
    - "utm_source"
    - "utm_medium"
    - "ref"

# Mang
network:
  user_agent: "CrawlBot/1.0"
  concurrent_requests: 10    # So ket noi dong thoi
  rate_limit: 2.0            # Request/giay/domain
  request_timeout: 30        # Giay
  respect_robots_txt: true
  retry_attempts: 3          # So lan thu lai khi loi
  retry_backoff: 2.0         # He so tang thoi gian cho (exponential)
  proxy: null                # VD: "http://proxy:8080"
  headers:                   # Header them vao moi request
    Accept-Language: "vi,en;q=0.9"

# Trinh duyet (cho trang JavaScript/SPA)
browser:
  enabled: false
  engine: "chromium"         # "chromium", "firefox", "webkit"
  wait_for: "networkidle"    # "load", "domcontentloaded", "networkidle"
  wait_timeout: 10           # Giay cho JS render xong
  pool_size: 3               # So browser context dong thoi
  patterns:                  # Chi dung browser cho cac URL khop pattern
    - "*/products/*"
    - "*/search*"

# Trich xuat du lieu
extraction:
  content: true              # Trich xuat noi dung text
  links: true                # Tim cac link
  assets: false              # Tim cac static assets (CSS, JS, anh)
  tables: false              # Trich xuat bang HTML thanh structured data
  mirror: false              # Tai toan bo mirror
  rules: []                  # Xem phan "Trich xuat tuy chinh"

# Xuat ket qua
output:
  directory: "./output"
  formats:
    - "json"
    - "csv"
  database: true
  database_path: "./output/crawl.db"
  mirror_directory: "./output/mirror"

# Log
logging:
  level: "INFO"              # DEBUG, INFO, WARNING, ERROR
  file: null                 # Duong dan file log (null = chi hien console)
  format: "text"             # "text" hoac "json"
```

---

## Trich xuat du lieu tuy chinh

Su dung `extraction.rules` trong file YAML de dinh nghia cach trich xuat du lieu tu cac trang web.

### Vi du: Trich xuat thong tin san pham

```yaml
extraction:
  rules:
    - name: "product"
      url_pattern: "*/products/*"     # Chi ap dung cho URL khop pattern nay
      fields:
        - name: "title"
          selector: "h1.product-title"  # CSS selector
          type: "text"                  # Lay noi dung text

        - name: "price"
          selector: "span.price"
          type: "text"

        - name: "description"
          xpath: "//div[@class='desc']"  # Hoac dung XPath
          type: "html"                   # Lay nguyen HTML

        - name: "image"
          selector: "img.product-image"
          type: "attribute"              # Lay gia tri attribute
          attribute: "src"

        - name: "categories"
          selector: "nav.breadcrumb a"
          type: "text"
          multiple: true                 # Tra ve danh sach (nhieu ket qua)
```

### Vi du: Trich xuat bai viet blog

```yaml
extraction:
  rules:
    - name: "article"
      url_pattern: "*/blog/*"
      fields:
        - name: "title"
          selector: "article h1"
          type: "text"
        - name: "author"
          selector: ".author-name"
          type: "text"
        - name: "published_date"
          selector: "time"
          type: "attribute"
          attribute: "datetime"
        - name: "content"
          selector: "article .content"
          type: "text"
```

### Cac loai field type

| Type | Mo ta | Vi du |
|------|-------|-------|
| `text` | Lay noi dung text (bo tag HTML) | `<h1>Hello</h1>` -> `Hello` |
| `html` | Lay nguyen HTML | `<h1>Hello</h1>` -> `<h1>Hello</h1>` |
| `attribute` | Lay gia tri attribute | `<img src="a.jpg">` -> `a.jpg` |

### Cac option bo sung

| Option | Mac dinh | Mo ta |
|--------|----------|-------|
| `selector` | | CSS selector (VD: `h1.title`, `div#main a`) |
| `xpath` | | XPath expression (VD: `//div[@class='content']`) |
| `multiple` | false | `true` = tra ve list tat ca matches |
| `attribute` | | Ten attribute can lay (dung voi `type: "attribute"`) |

Du lieu trich xuat duoc luu vao:
- Database: bang `extracted_data` (dang JSON)
- File: theo dinh dang ban chon (json/csv/jsonl)

---

## Crawl trang JavaScript (SPA)

Doi voi trang web su dung React, Vue, Angular... can headless browser de render:

### Cach 1: Bat browser cho toan bo

```bash
crawl run https://spa-app.com --browser
```

### Cach 2: Chi dung browser cho mot so trang (hieu qua hon)

```yaml
browser:
  enabled: true
  engine: "chromium"
  wait_for: "networkidle"    # Cho den khi mang ngung hoat dong
  wait_timeout: 10
  pool_size: 3               # 3 tab trinh duyet dong thoi
  patterns:
    - "*/products/*"         # Chi render trang san pham
    - "*/search*"            # Va trang tim kiem
```

Cac trang khong khop pattern se dung HTTP client (nhanh hon nhieu).

### Cai dat Playwright

```bash
pip install -e ".[browser]"
playwright install chromium
```

### Wait strategies

| Strategy | Mo ta | Khi nao dung |
|----------|-------|-------------|
| `load` | Cho den khi `onload` event | Trang don gian |
| `domcontentloaded` | Cho den khi DOM san sang | Trang tai asset cham |
| `networkidle` | Cho den khi khong con request mang | SPA phuc tap (mac dinh) |

---

## Mirror website

Tai toan bo website ve may tinh, giu nguyen cau truc thu muc:

```bash
crawl run https://example.com --mirror
```

Hoac trong YAML:

```yaml
extraction:
  mirror: true
  assets: true               # Tai ca CSS, JS, hinh anh

output:
  mirror_directory: "./output/mirror"
```

Ket qua:
```
output/mirror/
  example.com/
    index.html
    about.html
    css/
      style.css
    js/
      app.js
    images/
      logo.png
```

---

## Tiep tuc crawl da dung

Khi crawl bi gian doan (Ctrl+C, mat mang, crash...), ban co the tiep tuc tu cho dung:

### Buoc 1: Xem danh sach crawl run

```bash
crawl status
```

Output:
```
         Crawl Runs
ID       | Started            | Status    | Pages | Errors
---------+--------------------+-----------+-------+-------
a1b2c3d4 | 2024-01-15 10:30   | completed | 500   | 3
e5f6g7h8 | 2024-01-16 14:00   | failed    | 123   | 1
```

### Buoc 2: Tiep tuc run bi dung

```bash
crawl run --resume e5f6g7h8
```

Tool se:
- Tai lai danh sach URL da visit tu database
- Tai lai hang doi URL chua xu ly
- Tiep tuc crawl tu cho dung

**Luu y:** Config phai giu nguyen giua cac lan resume.

---

## Xuat du lieu

### Tu dong khi crawl

Khi chay `crawl run`, du lieu tu dong luu vao:
- **Database**: `./output/crawl.db` (SQLite)
- **File**: `./output/crawl_data.json` (hoac csv/jsonl tuy chon)

### Xuat thu cong sau khi crawl

```bash
# Xuat toan bo du lieu trich xuat
crawl export a1b2c3d4 -o all-data.json

# Xuat chi san pham sang CSV
crawl export a1b2c3d4 --rule product --format csv -o products.csv

# Xuat sang JSONL (1 dong = 1 ban ghi, tot cho data lon)
crawl export a1b2c3d4 --format jsonl -o data.jsonl
```

### Truy van truc tiep database

Database SQLite co cac bang:

| Bang | Noi dung |
|------|----------|
| `crawl_runs` | Lich su cac lan crawl |
| `pages` | Metadata moi trang (URL, title, status, thoi gian) |
| `extracted_data` | Du lieu trich xuat tu custom rules (JSON) |
| `assets` | Danh sach static assets da tim thay |
| `frontier` | Hang doi URL (cho resume) |
| `visited` | Danh sach URL da crawl (cho resume + dedup) |

Vi du truy van:
```bash
sqlite3 ./output/crawl.db "SELECT url, title FROM pages WHERE status_code = 200 LIMIT 10"
```

---

## Kien truc

```
Seeds -> Scheduler (hang doi URL + kiem tra trung lap)
            |
    Worker pool (N dong thoi)
            |
    RobotsChecker -> RateLimiter -> Fetcher (httpx hoac Playwright)
            |
        CrawlResult
            |
    Extractors (links, content, selectors, structured, assets)
            |
        Page + URL moi
            |
    Storage (Database + FileStore + Exporter)
```

### Cac module chinh

```
src/crawl/
  cli.py              # Giao dien dong lenh (Click)
  config.py            # Doc va validate file YAML
  models.py            # Cac data class
  engine/
    crawler.py         # Bo dieu phoi chinh (async pipeline)
    scheduler.py       # Hang doi URL (BFS/DFS, dedup, resume)
    fetcher.py         # HTTP client + headless browser
    robots.py          # Xu ly robots.txt
  extract/
    links.py           # Tim link trong trang
    content.py         # Trich xuat tieu de, text, metadata
    selectors.py       # Ap dung CSS/XPath rules tu config
    structured.py      # Trich xuat bang HTML
    assets.py          # Tim CSS, JS, hinh anh
  storage/
    database.py        # SQLite (WAL mode)
    filestore.py       # Luu file mirror
    exporters.py       # Xuat JSON/CSV/JSONL
  net/
    url_utils.py       # Chuan hoa URL, kiem tra trung lap
    rate_limiter.py    # Gioi han toc do (token bucket)
    middleware.py      # Retry, headers, encoding
  utils/
    log.py             # Log co cau truc (Rich)
    progress.py        # Hien thi tien trinh
```

---

## Phat trien

### Cai dat moi truong dev

```bash
git clone <repo-url>
cd crawl
pip install -e ".[dev,browser]"
playwright install chromium
```

### Chay test

```bash
pytest tests/ -v
```

### Lint va format

```bash
ruff check src/ tests/       # Kiem tra loi
ruff check --fix src/ tests/ # Tu dong sua
ruff format src/ tests/      # Format code
```

### Cau truc test

```
tests/
  conftest.py          # Fixtures chung (sample_html)
  test_config.py       # Test doc/validate config
  test_extractors.py   # Test trich xuat (links, content, tables, assets)
  test_storage.py      # Test database CRUD
  test_url_utils.py    # Test xu ly URL
```

---

## Vi du thuc te

### 1. Crawl blog va lay bai viet

```yaml
# blog-crawl.yaml
seeds:
  - "https://blog.example.com"

crawl:
  max_depth: 2
  max_pages: 100
  stay_on_domain: true

extraction:
  content: true
  rules:
    - name: "post"
      url_pattern: "*/post/*"
      fields:
        - name: "title"
          selector: "h1.post-title"
          type: "text"
        - name: "date"
          selector: "time.published"
          type: "attribute"
          attribute: "datetime"
        - name: "body"
          selector: "div.post-content"
          type: "text"
        - name: "tags"
          selector: "a.tag"
          type: "text"
          multiple: true

output:
  formats: ["json", "csv"]
```

```bash
crawl run --config blog-crawl.yaml
```

### 2. Mirror mot trang tai lieu

```bash
crawl run https://docs.example.com --mirror -d 5 -n 5000
```

### 3. Crawl trang SPA voi extraction rules

```yaml
# spa-crawl.yaml
seeds:
  - "https://shop.example.com"

browser:
  enabled: true
  engine: "chromium"
  wait_for: "networkidle"
  patterns:
    - "*/product/*"

extraction:
  rules:
    - name: "product"
      url_pattern: "*/product/*"
      fields:
        - name: "name"
          selector: "h1"
          type: "text"
        - name: "price"
          selector: "[data-testid='price']"
          type: "text"
        - name: "rating"
          selector: ".rating-value"
          type: "text"
        - name: "image"
          selector: "img.product-hero"
          type: "attribute"
          attribute: "src"

output:
  formats: ["json", "csv"]
```

```bash
crawl run --config spa-crawl.yaml
```

### 4. Crawl nhanh voi it gioi han

```bash
crawl run https://example.com \
  --concurrency 20 \
  --rate-limit 10.0 \
  --no-robots \
  -d 5 -n 10000 \
  -f json,csv
```

**Canh bao:** Dung `--no-robots` va rate-limit cao co the bi server chan IP.
