from selectolax.parser import HTMLParser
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

def match_signal(rules, domains_dict):
    global_tech_results = {}
    field_for_signal = {"path": "html-body", "header": "headers", "html-body": "html-body"}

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
                                    proof.append("Found in meta generator, having the weight of " + str(dictionary["confidence"]))
                else:
                    try:
                        field_name = field_for_signal[dictionary["signal_type"]]
                    except KeyError as e:
                        print("Unkown signal type, check Exception: " + str(e))
                        continue
                    if d["can_be_accessed"] and any(p in d[field_name] for p in dictionary["pattern"]):
                        local_confidence = local_confidence * (1 - dictionary["confidence"])
                        proof.append("Found in " + str(dictionary["pattern"]) + ", having the weight of " + str(dictionary["confidence"]))
            if local_confidence != 1:
                local_tech_results.update({technology_name : {"confidence" : 1 - local_confidence, "proof": proof}})
        global_tech_results = global_tech_results | local_tech_results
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

    f = open("results.json", "w")
    json.dump(results_dict, f, ensure_ascii=False, indent=2)

    with open("rules.yaml") as f:
        rules = normalize_ruleset(yaml.safe_load(f))

    print(match_signal(rules, results_dict))