import selectolax
from pandas import read_parquet
import pyarrow
import asyncio
import json
import yaml
from web_requests import *

# Changes elements that are NOT a list into a list in order to prevent exceptions in logic
def normalize_ruleset(rules):
    for technology_name, signal in rules.items():
        for dictionary in signal:
            if not isinstance(dictionary["pattern"], list):
                dictionary["pattern"] = [dictionary["pattern"]]
    return rules

# def match_signal(rules, domains_dict, confidence_dict):
#     for url, d in domains_dict.items():


if __name__ == '__main__':
    df = read_parquet('domains_list.snappy.parquet')

    # list_domains = df['root_domain'].to_list()
    list_domains = ['google.com', 'youtube.com', 'maducascas.com']
    results = asyncio.run(go_through_domains(list_domains))

    (results_dict_no_retry, results_list_retry) = classify_results(results)

    # Retry unavailable websites without a certificate
    # Mostly useful in case the webpage does not automatically divert HTTP connections to HTTPS automatically
    results_retry = asyncio.run(go_through_domains(results_list_retry, protocol_type='http://'))

    dict_retry = {d["url"]: d for d in results_retry}

    results_dict = results_dict_no_retry | dict_retry

    f = open("results.json", "w")
    json.dump(results_dict, f, ensure_ascii=False, indent=2)

    with open("rules.yaml") as f:
        rules = normalize_ruleset(yaml.safe_load(f))

    print(match_signal(rules, results_dict))