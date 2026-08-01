import aiohttp
import selectolax
import pandas as pd
import pyarrow
import asyncio

def read_parquet_file(file_location: str) -> pd.DataFrame:
    return pd.read_parquet(file_location)

async def get_response(url: str, semaphore, session):
    async with semaphore:
        async with session.get(url) as response:
            print("Status:", response.status)
            print("Content-type:", response.headers['content-type'])

            html = await response.text()
            print("Body:", html[:15], "...")


async def check_status(list_domains: list) -> None:
    semaphore = asyncio.Semaphore(10)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(30)) as session:
        await asyncio.gather(*(get_response(url, semaphore, session) for url in list_domains), return_exceptions=True)

if __name__ == '__main__':
    df = read_parquet_file('domains_list.snappy.parquet')
    list_domains = list(map(lambda x: 'https://' + x, df['root_domain'].to_list()))
    asyncio.run(check_status(list_domains))
