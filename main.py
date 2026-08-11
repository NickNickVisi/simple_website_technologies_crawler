from selectolax.parser import HTMLParser
from pandas import read_parquet
import pyarrow
import asyncio
import json
import yaml
from web_requests import *
from urllib.parse import urlparse
import re

def is_https(raw_url: str):
    return "https://" in raw_url

# Changes elements that are NOT a list into a list in order to prevent exceptions in logic
def normalize_ruleset(rules):
    for technology_name, signal in rules.items():
        for dictionary in signal:
            if not isinstance(dictionary["pattern"], list):
                dictionary["pattern"] = [dictionary["pattern"]]
    return rules

def unique_source_for_path(node_element, url: str, pattern) -> bool:
    very_raw_url = node_element.attributes.get("src") or node_element.attributes.get("href")
    # If the src= or href= is left empty, the attributes.get() function returns None, thus the need for this check
    if (very_raw_url is None):
        return False
    parsed_url = urlparse(very_raw_url)
    final_obtained_url = parsed_url.netloc.removeprefix("www.")
    website_url_normalised = url.removeprefix("www.")
    return (final_obtained_url == "" or final_obtained_url == website_url_normalised) and any(safe_regex_search(p, very_raw_url) for p in pattern)

def safe_regex_search(pattern: str, text: str) -> bool:
    try:
        result = re.search(pattern, text)
        return result
    except re.error as e:
        print("[DEBUG MESSAGE]: Search has caused an exception. Check rules.yaml. Exception: " + str(e))
        return False

def match_signal(rules, domains_dict: dict) -> dict:
    global_tech_results = {}
    field_for_signal = {"path": "html-body", "header": "headers", "html-body": "html-body", "cookie": "cookies",
                        "robots": "robots.txt", "dns_cname" : "dns_cname"}

    for url, d in domains_dict.items():
        local_tech_results = {}

        if d.get("html-body"):
            body_source = d["html-body"]
            body_source_name = "HTML Body"
        else:
            body_source = d.get("error_page_body", "")
            body_source_name = "Error Page Body"
        d["html-body"] = body_source

        if body_source:
            for technology_name, signal_list in rules.items():
                    local_confidence = 1
                    proof = []

                    for dictionary in signal_list:
                        if dictionary["signal_type"] == "meta_generator":
                                tree = HTMLParser(d["html-body"])
                                node = tree.css_first('meta[name="generator"]')
                                if node is not None:
                                    attribute = node.attributes.get("content")
                                    if attribute is not None:
                                        if any(safe_regex_search(p, attribute) for p in dictionary["pattern"]):
                                            local_confidence = local_confidence * (1 - dictionary["confidence"])
                                            proof.append("Found in meta generator, having the weight of " +
                                                        str(dictionary["confidence"]))
                                            
                        else:
                            try:
                                field_name = field_for_signal[dictionary["signal_type"]]
                            except KeyError as e:
                                print("Unkown signal type, check Exception: " + str(e))
                                continue
                            if dictionary["signal_type"] == "path":
                                tree = HTMLParser(d["html-body"])
                                node = tree.css('[src], [href]')
                                if any(unique_source_for_path(node_element, url, dictionary["pattern"]) for node_element in node):
                                    local_confidence = local_confidence * (1 - dictionary["confidence"])
                                    proof.append("Found in " + str(dictionary["signal_type"]) + ", having the weight of "
                                                    + str(dictionary["confidence"]))
                                    
                            elif dictionary["signal_type"] in ("header", "cookie"):
                                key_value = d[field_name].get(dictionary["key"])
                                if key_value is None:
                                    continue
                                if any(safe_regex_search(p, key_value) for p in dictionary["pattern"]):
                                    local_confidence = local_confidence * (1 - dictionary["confidence"])
                                    proof.append("Found in " + str(dictionary["signal_type"]) + ", having the weight of "
                                                    + str(dictionary["confidence"]))

                            elif any(safe_regex_search(p, d[field_name]) for p in dictionary["pattern"]):
                                local_confidence = local_confidence * (1 - dictionary["confidence"])
                                proof.append("Found in " + str(dictionary["signal_type"]) + ", having the weight of "
                                                + str(dictionary["confidence"]))
                                
                    if 1 - local_confidence >= 0.5:
                        local_tech_results.update({technology_name : {"confidence" : round(1 - local_confidence, 4), "proof": proof}})
        else:
            local_tech_results = { "No_tech_name" : {"confidence" : 0, "proof": ["Unable to reach website."]}}
        global_tech_results = global_tech_results | {url : local_tech_results}
    return global_tech_results

if __name__ == '__main__':
    df = read_parquet('domains_list.snappy.parquet')

    list_domains = df['root_domain'].to_list()
    # list_domains = ['google.com', 'youtube.com', 'maducascas.com', 'alexnegrescu.wordpress.com', 'www.airsoftpark-arges.ro']
    results = asyncio.run(go_through_domains(list_domains))

    (results_dict_no_retry, results_list_retry) = classify_results(results)

    # Retry unavailable websites without a certificate
    # Mostly useful in case the webpage does not automatically divert HTTP connections to HTTPS automatically
    results_retry = asyncio.run(go_through_domains(results_list_retry, protocol_type='http://'))

    dict_retry = {d["url"]: d for d in results_retry}

    results_dict = results_dict_no_retry | dict_retry

    succesful_https_list = [url for url,d in results_dict.items() if d["can_be_accessed"] and is_https(d["final-url"])]

    succesful_http_list = [url for url,d in results_dict.items() if d["can_be_accessed"] and not is_https(d["final-url"])]

    results_robots_https = asyncio.run(go_through_domains(succesful_https_list, protocol_type='https://', path='/robots.txt'))

    results_robots_http = asyncio.run(go_through_domains(succesful_http_list, protocol_type='http://', path='/robots.txt'))

    medium_robots_results = {d["url"]: d for d in results_robots_http}

    medium_robots_results_https = {d["url"]: d for d in results_robots_https}

    final_robots_results = medium_robots_results | medium_robots_results_https

    for url, d in results_dict.items():
        if url in final_robots_results and final_robots_results[url]["can_be_accessed"]:
            d["robots.txt"] = final_robots_results[url]["html-body"]
        else:
            d["robots.txt"] = ""

    cname_results = asyncio.run(cname_request_handler(list_domains))

    cname_results_dict = {d["url"]: d for d in cname_results}

    for url, d in results_dict.items():
            if cname_results_dict[url]["has_cname"]:
                d["dns_cname"] = cname_results_dict[url]["cname_results"]
            else:
                d["dns_cname"] = ""

    with open("rules.yaml") as f:
        rules = normalize_ruleset(yaml.safe_load(f))

    final_results = match_signal(rules, results_dict)

    f = open("results.json", "w")
    json.dump(final_results, f, ensure_ascii=False, indent=2)
