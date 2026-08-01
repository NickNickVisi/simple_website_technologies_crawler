import aiohttp
import selectolax
import pandas as pd
import pyarrow
import asyncio

def read_parquet_file(file_location: str) -> pd.DataFrame:
    return pd.read_parquet(file_location)

async def get_response(url: str):
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            print("Status:", response.status)
            print("Content-type:", response.headers['content-type'])

            html = await response.text()
            print("Body:", html[:15], "...")


if __name__ == '__main__':
    df = read_parquet_file('domains_list.snappy.parquet')
    print(df.head())
    asyncio.run(get_response('https://google.com'))
