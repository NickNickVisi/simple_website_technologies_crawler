# Website Technology Scraper

An asynchronous Python scraper that checks a list of domains for signals associated with website technologies such as WordPress, Shopify, Wix, and Squarespace. For each detected technology, the output includes a confidence score and the signals that contributed to it.

## How it works

The scraper reads domains from a CSV input, requests each website over HTTPS, retries selected connection and TLS failures over HTTP, fetches robots.txt for reachable sites, and looks up DNS CNAME records. It then compares response headers, cookies, HTML, resource paths, robots rules, and CNAMEs against the fingerprints in config/rules.yaml.

Matched signal weights are combined with a noisy-OR calculation. A technology is included when its combined confidence reaches 0.5. The request concurrency is currently limited to 10.

## Requirements

- Python 3.11 or newer
- The packages listed in requirements.txt

## Setup and run

From the repository root, create and activate a virtual environment, install dependencies, and run the package:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m webscraper
```

The input and rules are resolved relative to the project, so the command can be run from the repository root without changing paths in the code.

## Input

data/domains.csv must contain a root_domain header and one domain per row, for example example.com (without a URL scheme). The current input contains 200 domains.

To convert another Parquet file with a root_domain column, run python -m webscraper.convert_parquet_to_csv path/to/domains.parquet. The converter writes data/domains.csv by default; pass a second path to choose a different output file.

## Output

Each run overwrites results/results.json. The JSON object is keyed by domain; each value contains detected technologies, confidence scores, and proof strings. When no response body is available, the current matcher emits a No_tech_name placeholder.

## Fingerprint rules

config/rules.yaml maps each technology to one or more signals. A signal has a signal_type, a regex pattern, and a confidence weight. Header and cookie rules also specify a key. Supported signal types are header, cookie, meta_generator, path, html-body, robots, and dns_cname.

## Project layout

```text
config/rules.yaml                    Technology fingerprints
data/domains.csv                     Domain input
results/results.json                 Most recent output
webscraper/convert_parquet_to_csv.py    Optional Parquet-to-CSV converter
webscraper/__main__.py               Pipeline entry point
webscraper/web_requests.py           HTTP and DNS requests
webscraper/signal_analysis.py        Fingerprint matching
```

Run the scraper with `python -m webscraper` from the repository root.

## Current limitations

- Signal matching currently runs only when a response body is available. Header, cookie, or CNAME evidence can therefore be skipped when a response has no body.
- Responses with status codes other than 403 and 404 do not retain their headers or body, which can discard potentially useful evidence.
- asyncio.gather uses return_exceptions=True; exceptional results need to be handled before downstream code treats them as dictionaries.
- Fingerprints and confidence values are heuristic. A single crawl is a snapshot, and weak HTML keyword matches can produce false positives.
- Results are accumulated in memory, so the current approach is intended for small batches rather than millions of domains.
