import aiohttp
import selectolax
import pandas as pd
import pyarrow
import asyncio
import json

def read_parquet_file(file_location: str) -> pd.DataFrame:
    return pd.read_parquet(file_location)

async def get_response(url: str, semaphore, session):
    async with semaphore:
        try:
            async with session.get(url) as response:
                return {"url": url, "success": True, "status": str(response.status), "headers": str(response.headers), "cookies": str(response.cookies), "final-url": str(response.url), "html-body" : await response.text()}            
        except aiohttp.ClientError as e:
            return {"url": url, "success": False, "reason": str(e)}
        except asyncio.TimeoutError as e:
            return {"url": url, "success": False, "reason": str(e)}
        except UnicodeDecodeError as e:
            return {"url": url, "success": False, "reason": str(e)}


async def go_through_domains(list_domains: list):
    semaphore = asyncio.Semaphore(10)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(30)) as session:
        results = await asyncio.gather(*(get_response(url, semaphore, session) for url in list_domains), return_exceptions=True)
    return results

if __name__ == '__main__':
    df = read_parquet_file('domains_list.snappy.parquet')
    list_domains = list(map(lambda x: 'https://' + x, df['root_domain'].to_list()))
    results = asyncio.run(go_through_domains(list_domains))
    results_dict = {d["url"]: d for d in results}
    f = open("results.json", "w")
    json.dump(results_dict, f, ensure_ascii=False, indent=2)