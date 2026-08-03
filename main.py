import aiohttp
import selectolax
from pandas import read_parquet
import pyarrow
import asyncio
import json
import charset_normalizer

def resolve_charset(response, body:bytes) -> str:
    best = charset_normalizer.from_bytes(body).best()
    encoding = best.encoding if best else 'latin-1'
    return encoding

async def get_response(url: str, protocol_type: str, semaphore, session) -> dict:
    async with semaphore:
        try:
            async with session.get(protocol_type + url) as response:
                if response.status >= 400:
                    return {"url": url, "can_be_accessed": False, "error_type": str(response.status), "reason": "Check status"} 
                else:
                    raw = await response.read()
                    encoding = resolve_charset(response, raw)
                    return {"url": url, "can_be_accessed": True, "status": str(response.status), "headers": str(response.headers), 
                            "cookies": str(response.cookies), "final-url": str(response.url),
                            "html-body" : await response.text(encoding=encoding, errors='replace')}            
        except aiohttp.ClientConnectorCertificateError as e:
            return {"url": url, "can_be_accessed": False, "error_type": "Certificate Error", "reason": str(e)} 
        except aiohttp.ClientConnectorSSLError as e:
            return {"url": url, "can_be_accessed": False, "error_type": "SSL Error", "reason": str(e)}
        except aiohttp.ClientError as e:
            return {"url": url, "can_be_accessed": False, "error_type": "Client Error", "reason": str(e)}
        except asyncio.TimeoutError as e:
            return {"url": url, "can_be_accessed": False, "error_type": "Timeout Error", "reason": str(e)}
        except UnicodeDecodeError as e:
            return {"url": url, "can_be_accessed": False, "error_type": "Unicode Decode Error", "reason": str(e)}
        except Exception as e:
            return {"url": url, "can_be_accessed": False, "error_type": "Exception Not On List", "reason": str(e)}


async def go_through_domains(list_domains: list, protocol_type: str='https://') -> list:
    User_Agent = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'} 
    semaphore = asyncio.Semaphore(10)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(30), fallback_charset_resolver=resolve_charset,
                                     headers=User_Agent) as session:
        results = await asyncio.gather(*(get_response(url, protocol_type, semaphore, session) for url in list_domains),
                                       return_exceptions=True)
    return results

def classify_results(brute_domains_list: list) -> tuple[dict, list]:
    results_dict_no_retry = dict()
    results_list_retry = list()

    for d in brute_domains_list:
        if d['can_be_accessed'] == True:
            results_dict_no_retry.update({d["url"]: d})
        else:
            if d['error_type'] == "Certificate Error":
                results_list_retry.append(d["url"])
            else:
                results_dict_no_retry.update({d["url"]: d})
    return (results_dict_no_retry, results_list_retry)

if __name__ == '__main__':
    df = read_parquet('domains_list.snappy.parquet')

    list_domains = df['root_domain'].to_list()
    # list_domains = ['google.com', 'youtube.com', 'maducascas.com']
    results = asyncio.run(go_through_domains(list_domains))

    (results_dict_no_retry, results_list_retry) = classify_results(results)

    results_retry = asyncio.run(go_through_domains(results_list_retry, protocol_type='http://'))

    dict_retry = {d["url"]: d for d in results_retry}

    results_dict = results_dict_no_retry | dict_retry

    f = open("results.json", "w")
    json.dump(results_dict, f, ensure_ascii=False, indent=2)