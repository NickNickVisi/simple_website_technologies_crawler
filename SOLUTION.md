# Solution explanation / presentation

## Overview

The presented tool is a web crawler that identifies technologies used in building a website. The project is written entirely in Python, with the help of multiple modules `aiohttp`, `selectolax` and `aiodns`. This stack is specifically useful for parallel requests to multiple websites, as opposed to sequential requests, for temporal efficiency. The CPU is not doing any heavy lifting, while the I/O component has to responsibly hold concurrent sessions. `asyncio` only runs on one thread. While request is waiting for a response from a domain, the event loop continues to another request instead of waiting, thus hundreds of connections can be kept open without the cost of real threads.

## Pipeline architecture

The script follows 4 waves of requests. The first wave is HTTPS for all domains. The ones that fail with certain exceptions, such as `Certificate Error` or `SSL Error`, are stored. The stored domains are then tried with the HTTP protocol. Then, `robots.txt` is checked for both secured and unsecured websites. Finally, the `CNAME` is checked, independent from HTTP.

The reason the requests are kept separate is because intermediary data is needed in order to know how the next request is structured; `robots.txt` requires the correct protocol.


## Detection engine

The crawler currently supports 7 types of signals:
- `headers`; checks the headers in the session;
- `cookie`; checks the session cookies given a key;
- `meta_generator`; checks page compiler or generator;
- `path`; checks if the resources are on the same domain, excluding foreign references;
- `html-body`; checks the html-body for keywords; 
- `robots`; checks the `robots.txt` file for any words;
- `dns_cname`; verifies where the DNS points to.

Instead of assuming every found signal automatically means the website uses that technology, every signal has its own independent weight. To accumulate the proof, the formula `1 - Π(1 - c_i)` is used, where `Π` is the product across all matched signals for a technology. Weaker signals can justify a stronger conclusion, similar to bread crumbs.

Not every signal is saved in the final answer; a threshold of `0.5` has to be passed.

## Design choices

Initially, I had a simple regex filter that looked up `wp-content` anywhere on a page, including resources hosted on other websites. Disney contained a foreign source that matched the string, thus being classified as a false-positive. In order to fix this, I have decided to add same-origin checks. During an attempt at modularizing the code, I have accidentally recreated the bug, combining type-check and match-check in the same if.

Certain 403/404 pages are Akamai blocks; no signals could be accessed. However, some CMS pages do keep useful signals that can be checked against the filters. A Dealer.com cookie leak helped me figure out another technology missing from `rules.yaml`.

## Scouting process

Initially, I have used open-sourced fingerprints. When certain websites had no match, I compared what I found, using tools such as `curl` or `wget`, to what the code scraped.

These discoveries included: Squarespace, signal on `Server` header, not just `X-ServedBy`, `Dealer.com`, found a diagnostic cookie, `ddc_diag_akam_clientIP`, found on error pages as well, GoDaddy Website Builder, `meta_generator`, `Google Fonts` and `Font Awesome`, which had the largest numerical impact on detections, roughly 126 added for all domains.

Initially, on all websites `330 technologies` were found. Regex fixes raised the number to `432`. By adding the aforementioned technologies from manual scouting, the number reached 565 non-unique technology detections across all domains.