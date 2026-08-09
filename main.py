from selectolax.parser import HTMLParser
from pandas import read_parquet
import pyarrow
import asyncio
import json
import yaml
from web_requests import *
from urllib.parse import urlparse

def is_https(raw_url: str):
    return "https://" in raw_url

# Changes elements that are NOT a list into a list in order to prevent exceptions in logic
def normalize_ruleset(rules):
    for technology_name, signal in rules.items():
        for dictionary in signal:
            if not isinstance(dictionary["pattern"], list):
                dictionary["pattern"] = [dictionary["pattern"]]
    return rules

def unique_source_for_path(node_element, url: str, pattern):
    very_raw_url = node_element.attributes.get("src") or node_element.attributes.get("href")
    # If the src= or href= is left empty, the attributes.get() function returns None, thus the need for this check
    if (very_raw_url is None):
        return False
    parsed_url = urlparse(very_raw_url)
    final_obtained_url = parsed_url.netloc.removeprefix("www.")
    website_url_normalised = url.removeprefix("www.")
    return (final_obtained_url == "" or final_obtained_url == website_url_normalised) and any(p in very_raw_url for p in pattern)

def match_signal(rules, domains_dict: dict) -> dict:
    global_tech_results = {}
    field_for_signal = {"path": "html-body", "header": "headers", "html-body": "html-body", "cookie": "cookies",
                        "robots": "robots.txt"}

    for url, d in domains_dict.items():
        local_tech_results = {}
        for technology_name, signal_list in rules.items():
            local_confidence = 1
            proof = []
            for dictionary in signal_list:
                if dictionary["signal_type"] == "meta_generator":
                    if d["can_be_accessed"]:
                        tree = HTMLParser(d["html-body"])
                        node = tree.css_first('meta[name="generator"]')
                        if node is not None:
                            attribute = node.attributes.get("content")
                            if attribute is not None:
                                if any(p in attribute for p in dictionary["pattern"]):
                                    local_confidence = local_confidence * (1 - dictionary["confidence"])
                                    proof.append("Found in meta generator, having the weight of " +
                                                  str(dictionary["confidence"]))
                else:
                    try:
                        field_name = field_for_signal[dictionary["signal_type"]]
                    except KeyError as e:
                        print("Unkown signal type, check Exception: " + str(e))
                        continue
                    if d["can_be_accessed"]:
                        if dictionary["signal_type"] == "path":
                            tree = HTMLParser(d["html-body"])
                            node = tree.css('[src], [href]')
                            if any(unique_source_for_path(node_element, url, dictionary["pattern"]) for node_element in node):
                                local_confidence = local_confidence * (1 - dictionary["confidence"])
                                proof.append("Found in " + str(dictionary["signal_type"]) + ", having the weight of "
                                              + str(dictionary["confidence"]))
                        elif any(p in d[field_name] for p in dictionary["pattern"]):
                            local_confidence = local_confidence * (1 - dictionary["confidence"])
                            proof.append("Found in " + str(dictionary["signal_type"]) + ", having the weight of "
                                          + str(dictionary["confidence"]))
            if local_confidence != 1:
                local_tech_results.update({technology_name : {"confidence" : round(1 - local_confidence, 4), "proof": proof}})
        global_tech_results = global_tech_results | {url : local_tech_results}
    return global_tech_results

if __name__ == '__main__':
    df = read_parquet('domains_list.snappy.parquet')

    # list_domains = df['root_domain'].to_list()
    list_domains = ['google.com', 'youtube.com', 'maducascas.com', 'alexnegrescu.wordpress.com', 'www.airsoftpark-arges.ro']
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
        if url in final_robots_results:
            d["robots.txt"] = final_robots_results[url]["html-body"]
        else:
            d["robots.txt"] = ""

    with open("rules.yaml") as f:
        rules = normalize_ruleset(yaml.safe_load(f))

    final_results = match_signal(rules, results_dict)

    f = open("results.json", "w")
    json.dump(final_results, f, ensure_ascii=False, indent=2)
