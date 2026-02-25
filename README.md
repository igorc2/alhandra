## Supermarket Price Crawler

This project is a small crawler that can search supermarket websites (e.g. Continente and Pingo Doce) and compare product prices.

### Tech stack

- **Language**: Python 3.11+
- **Scraping**: Playwright (headless browser) + simple HTML parsing
- **CLI**: Typer-based command line to run crawls and compare prices

### Setup

1. Create and activate a virtualenv (optional but recommended).
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Install Playwright browsers:

```bash
playwright install
```

### Usage

Search for a product name across all supermarkets and print the prices:

```bash
python -m price_crawler compare "leite meio gordo"
```

This will:

- run each supermarket crawler adapter
- normalise results into a common `Product` model
- sort by price and print a small comparison table

### Legal and ethical notes

- This code is for **personal / educational use**.
- Always respect each supermarket's **Terms of Service**, **robots.txt**, and applicable laws before crawling.
- Avoid aggressive crawling: keep request rates low and cache results when possible.

