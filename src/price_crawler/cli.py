from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Dict, List, Sequence

import typer
from playwright.async_api import async_playwright
from rich.console import Console
from rich.table import Table

from .aldi import AldiCrawler
from .auchan import AuchanCrawler
from .continente import ContinenteCrawler
from .models import Product
from .pingo_doce import PingoDoceCrawler
from .product_names import display_name, normalize_product_name

app = typer.Typer(help="Supermarket price crawler")
console = Console()


async def _search_all(query: str, limit: int = 10) -> List[Product]:
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()

        try:
            aldi = AldiCrawler(context)
            auchan = AuchanCrawler(context)
            continente = ContinenteCrawler(context)
            pingo_doce = PingoDoceCrawler(context)

            aldi_task = asyncio.create_task(aldi.search(query, limit=limit))
            auchan_task = asyncio.create_task(auchan.search(query, limit=limit))
            continente_task = asyncio.create_task(continente.search(query, limit=limit))
            pingo_doce_task = asyncio.create_task(pingo_doce.search(query, limit=limit))

            aldi_results, auchan_results, continente_results, pingo_doce_results = await asyncio.gather(
                aldi_task, auchan_task, continente_task, pingo_doce_task
            )

            products: List[Product] = []
            products.extend(aldi_results)
            products.extend(auchan_results)
            products.extend(continente_results)
            products.extend(pingo_doce_results)
            products.sort(key=lambda p: p.price)
            return products
        finally:
            await context.close()
            await browser.close()


def _render_table(products: List[Product]) -> None:
    if not products:
        console.print("[yellow]No products found.[/yellow]")
        return

    table = Table(title="Price comparison", show_lines=False)
    table.add_column("Supermarket", style="cyan", no_wrap=True)
    table.add_column("Name", style="white")
    table.add_column("Price", style="green", justify="right")
    table.add_column("Currency", style="white", justify="center")
    table.add_column("URL", style="blue", overflow="fold")

    for p in products:
        table.add_row(
            p.supermarket,
            p.name,
            f"{p.price:.2f}",
            p.currency,
            p.url or "",
        )

    console.print(table)


@app.command()
def compare(
    query: str = typer.Argument(..., help="Product name to search for"),
    limit: int = typer.Option(10, help="Max products per supermarket"),
) -> None:
    """
    Search all supported supermarkets and compare product prices.
    """

    products = asyncio.run(_search_all(query, limit=limit))
    _render_table(products)


def _render_html(
    results: Dict[str, Sequence[Product]],
    output_path: Path,
    config_by_label: Dict[str, dict] | None = None,
) -> None:
    rows: List[str] = []
    config_by_label = config_by_label or {}
    # Group by search label and then by normalized product name, attaching each supermarket's
    # offer to the same logical product row.
    for label, products in results.items():
        extra_brands = config_by_label.get(label, {}).get("brands")
        if extra_brands is not None and not isinstance(extra_brands, list):
            extra_brands = [extra_brands] if extra_brands else []
        # Group by normalized name so "LEITE AGROS UHT MEIO GORDO 1L" and "Leite UHT Meio Gordo Agros" merge
        by_name: Dict[str, Dict[str, Product]] = {}
        for p in products:
            raw = p.name.strip()
            if not raw:
                continue
            name_key = normalize_product_name(raw, extra_brands=extra_brands)
            if not name_key:
                name_key = raw.lower()
            by_name.setdefault(name_key, {})
            by_name[name_key][p.supermarket] = p

        # Stable ordering: sort by normalized name within each label
        for norm_name in sorted(by_name.keys()):
            offers = by_name[norm_name]
            aldi = offers.get("Aldi")
            auchan = offers.get("Auchan")
            continente = offers.get("Continente")
            pingo_doce = offers.get("Pingo Doce")

            def price_cell(prod: Product | None) -> str:
                if prod is None:
                    return "<span class='price-missing'>—</span>"
                price_display = f"{prod.price:.2f}".replace(".", ",") + " €"
                link_html = (
                    f"<a href=\"{prod.url}\" target=\"_blank\" "
                    f'rel="noopener noreferrer" class="link-icon" '
                    f'aria-label="Abrir página do produto">↗</a>'
                    if prod.url
                    else ""
                )
                return f"<span class='price-value'>{price_display}</span> {link_html}"

            display = display_name(norm_name)
            rows.append(
                "<tr>"
                f"<td class='label-col'>{label}</td>"
                f"<td class='name-col'>{display}</td>"
                f"<td class='price-col aldi-col'>{price_cell(aldi)}</td>"
                f"<td class='price-col auchan-col'>{price_cell(auchan)}</td>"
                f"<td class='price-col continente-col'>{price_cell(continente)}</td>"
                f"<td class='price-col pingo-col'>{price_cell(pingo_doce)}</td>"
                "</tr>"
            )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Supermarket price comparison</title>
  <style>
    :root {{
      --bg: #0f172a;
      --card-bg: #020617;
      --accent: #22c55e;
      --accent-soft: rgba(34, 197, 94, 0.1);
      --accent-border: rgba(34, 197, 94, 0.25);
      --border-subtle: rgba(148, 163, 184, 0.3);
      --text: #e5e7eb;
      --muted: #9ca3af;
      --danger: #ef4444;
    }}

    * {{
      box-sizing: border-box;
    }}

    body {{
      margin: 0;
      padding: 24px;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: radial-gradient(circle at top, #1e293b 0, #020617 55%);
      color: var(--text);
    }}

    .page {{
      max-width: 1200px;
      margin: 0 auto;
    }}

    header {{
      margin-bottom: 24px;
    }}

    h1 {{
      margin: 0 0 4px;
      font-size: clamp(1.6rem, 2.4vw, 2.1rem);
      font-weight: 650;
      letter-spacing: -0.03em;
    }}

    .subtitle {{
      font-size: 0.9rem;
      color: var(--muted);
    }}

    .card {{
      background: radial-gradient(circle at top left, #020617 0, #020617 40%, #020617 100%);
      border-radius: 18px;
      border: 1px solid var(--accent-border);
      box-shadow:
        0 18px 45px rgba(15, 23, 42, 0.9),
        0 0 0 1px rgba(15, 23, 42, 0.8);
      padding: 18px 18px 10px;
      backdrop-filter: blur(18px);
    }}

    .table-wrapper {{
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }}

    table {{
      border-collapse: collapse;
      width: 100%;
      min-width: 720px;
      font-size: 0.9rem;
    }}

    thead tr {{
      background: linear-gradient(90deg, rgba(15, 23, 42, 0.9), rgba(15, 23, 42, 0.7));
    }}

    th, td {{
      padding: 9px 10px;
      text-align: left;
      border-bottom: 1px solid var(--border-subtle);
      vertical-align: top;
    }}

    th {{
      font-weight: 550;
      color: #e5e7eb;
      position: sticky;
      top: 0;
      z-index: 1;
      backdrop-filter: blur(10px);
    }}

    tbody tr:nth-child(even) {{
      background: rgba(15, 23, 42, 0.7);
    }}

    tbody tr:nth-child(odd) {{
      background: rgba(15, 23, 42, 0.4);
    }}

    tbody tr:hover {{
      background: rgba(30, 64, 175, 0.28);
    }}

    .pill {{
      display: inline-flex;
      align-items: center;
      padding: 2px 8px;
      border-radius: 999px;
      background: var(--accent-soft);
      border: 1px solid var(--accent-border);
      font-size: 0.78rem;
      color: var(--accent);
      font-weight: 500;
      white-space: nowrap;
    }}

    .label-col {{
      font-weight: 520;
      color: #e5e7eb;
    }}

    .name-col {{
      max-width: 360px;
    }}

    .price-col {{
      font-variant-numeric: tabular-nums;
      text-align: right;
      white-space: nowrap;
    }}

    .price-value {{
      display: inline-block;
      min-width: 5.2rem;
    }}

    .price-missing {{
      color: var(--muted);
    }}

    .price-col .link-icon {{
      color: var(--accent);
      text-decoration: none;
      font-size: 0.85rem;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 1.6rem;
      height: 1.6rem;
      border-radius: 999px;
      background: var(--accent-soft);
      border: 1px solid var(--accent-border);
    }}

    .price-col .link-icon:hover {{
      text-decoration: underline;
    }}

    @media (max-width: 768px) {{
      body {{
        padding: 16px;
      }}

      .card {{
        padding: 14px 12px 8px;
      }}

      table {{
        min-width: 640px;
        font-size: 0.82rem;
      }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <header>
      <h1>Supermarket price comparison</h1>
      <p class="subtitle">Generated from your configured product list.</p>
    </header>

    <section class="card">
      <div class="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Product label</th>
              <th>Product</th>
              <th style="text-align:right;">Aldi</th>
              <th style="text-align:right;">Auchan</th>
              <th style="text-align:right;">Continente</th>
              <th style="text-align:right;">Pingo Doce</th>
            </tr>
          </thead>
          <tbody>
            {''.join(rows)}
          </tbody>
        </table>
      </div>
    </section>
  </div>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")


@app.command("compare-list")
def compare_list(
    config: Path = typer.Argument(
        ...,
        exists=True,
        dir_okay=False,
        readable=True,
        help="Path to a JSON file with products to compare.",
    ),
    output: Path = typer.Option(
        Path("comparison.html"),
        "--output",
        "-o",
        help="Path to the output HTML file.",
    ),
    limit: int = typer.Option(10, help="Max products per supermarket and product."),
) -> None:
    """
    Compare a list of products defined in a JSON file and write an HTML table.

    The JSON file should contain a list of objects like:

    [
      { "id": "leite_meio_gordo", "query": "leite meio gordo" },
      { "id": "cafe_moido", "query": "café moído", "brands": ["Marca X"] }
    ]

    Optional "brands" per item: list of brand names used to normalize product names
    so different stores (e.g. "LEITE AGROS 1L" vs "Leite Meio Gordo Agros") group together.
    """

    data = json.loads(config.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise typer.BadParameter("Config JSON must be a list of product definitions.")

    products_by_label: Dict[str, List[Product]] = {}
    config_by_label: Dict[str, dict] = {}
    for item in data:
        if not isinstance(item, dict):
            continue
        label = str(item.get("id") or item.get("label") or item.get("query") or "").strip()
        query = str(item.get("query") or "").strip()
        if not label or not query:
            continue

        console.print(f"[cyan]Searching for:[/cyan] {label} ({query})")
        products = asyncio.run(_search_all(query, limit=limit))
        products_by_label[label] = products
        config_by_label[label] = item

    _render_html(products_by_label, output, config_by_label=config_by_label)
    console.print(f"[green]HTML comparison written to:[/green] {output}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()

