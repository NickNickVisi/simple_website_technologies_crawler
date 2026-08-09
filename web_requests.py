import aiohttp
import charset_normalizer
import asyncio

# Function resolves the charset of a website in case UTF fails
def resolve_charset(response, body:bytes) -> str:
    best = charset_normalizer.from_bytes(body).best()
    encoding = best.encoding if best else 'latin-1'
    return encoding

async def get_response(url: str, protocol_type: str, semaphore, session, path: str) -> dict:
    async with semaphore:
        try:
            async with session.get(protocol_type + url + path) as response:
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

async def go_through_domains(list_domains: list, protocol_type: str='https://', path: str="") -> list:
    # A mock user agent so the website does not think the script is a bot
    User_Agent = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/122.0.0.0 Safari/537.36'} 
    semaphore = asyncio.Semaphore(10)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(30), fallback_charset_resolver=resolve_charset,
                                     headers=User_Agent) as session:
        results = await asyncio.gather(*(get_response(url, protocol_type, semaphore, session, path) for url in list_domains),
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
