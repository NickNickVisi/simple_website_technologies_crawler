from pathlib import Path
from pandas import read_csv
import asyncio
import json
import yaml
from .signal_analysis import match_signal
from .web_requests import go_through_domains, classify_results, cname_request_handler

PROJECT_ROOT = Path(__file__).resolve().parents[1]

def is_https(raw_url: str):
    return "https://" in raw_url

# Changes elements that are NOT a list into a list in order to prevent exceptions in logic
def normalize_ruleset(rules):
    for technology_name, signal in rules.items():
        for dictionary in signal:
            if not isinstance(dictionary["pattern"], list):
                dictionary["pattern"] = [dictionary["pattern"]]
    return rules

if __name__ == '__main__':
    df = read_csv(PROJECT_ROOT / 'data' / 'domains.csv')

    list_domains = df['root_domain'].to_list()
    results = asyncio.run(go_through_domains(list_domains))

    (results_dict_no_retry, results_list_retry) = classify_results(results)

    # Retry unavailable websites without a certificate
    # Mostly useful in case the webpage does not automatically divert HTTP connections to HTTPS automatically
    results_retry = asyncio.run(go_through_domains(results_list_retry, protocol_type='http://'))

    # Conversion from list to dict
    dict_retry = {d["url"]: d for d in results_retry}

    # Dictionary containing all final results from web requests to website list
    results_dict = results_dict_no_retry | dict_retry

    succesful_https_list = [url for url,d in results_dict.items() if d["can_be_accessed"] and is_https(d["final-url"])]

    succesful_http_list = [url for url,d in results_dict.items() if d["can_be_accessed"] and not is_https(d["final-url"])]

    # List containing results from accessing robots.txt file for websites with HTTPS 
    results_robots_https = asyncio.run(go_through_domains(succesful_https_list, protocol_type='https://', path='/robots.txt'))

    # List containing results from accessing robots.txt file for websites with HTTP
    results_robots_http = asyncio.run(go_through_domains(succesful_http_list, protocol_type='http://', path='/robots.txt'))

    # Conversion from list to dict
    medium_robots_results = {d["url"]: d for d in results_robots_http}
    medium_robots_results_https = {d["url"]: d for d in results_robots_https}

    # Dictionary containing results of all requests to /robots.txt pats
    final_robots_results = medium_robots_results | medium_robots_results_https

    # Saving URL in the final biggest dictionary
    for url, d in results_dict.items():
        if url in final_robots_results and final_robots_results[url]["can_be_accessed"]:
            d["robots.txt"] = final_robots_results[url]["html-body"]
        else:
            d["robots.txt"] = ""

    # CNAME results
    cname_results = asyncio.run(cname_request_handler(list_domains))

    # Conversion from list to dict
    cname_results_dict = {d["url"]: d for d in cname_results}

    for url, d in results_dict.items():
            if cname_results_dict[url]["has_cname"]:
                d["dns_cname"] = cname_results_dict[url]["cname_results"]
            else:
                d["dns_cname"] = ""

    with open(PROJECT_ROOT / "config" / "rules.yaml") as f:
        rules = normalize_ruleset(yaml.safe_load(f))

    final_results, number_of_tech = match_signal(rules, results_dict)

    results_path = PROJECT_ROOT / "results" / "results.json"
    results_path.parent.mkdir(parents=True, exist_ok=True)
    with open(results_path, "w") as f:
        json.dump(final_results, f, ensure_ascii=False, indent=2)

    # Overall found technologies, not unique
    print("Number of found technologies: " + str(number_of_tech))
