import re
from urllib.parse import urlparse
from selectolax.parser import HTMLParser

# Gets only one source in order not to increase probability by having multiple paths for src or href
def unique_source_for_path(node_element, url: str, pattern) -> bool:
    very_raw_url = node_element.attributes.get("src") or node_element.attributes.get("href")
    # If the src= or href= is left empty, the attributes.get() function returns None, thus the need for this check
    if (very_raw_url is None):
        return False
    parsed_url = urlparse(very_raw_url)
    final_obtained_url = parsed_url.netloc.removeprefix("www.")
    website_url_normalised = url.removeprefix("www.")
    return (final_obtained_url == "" or final_obtained_url == website_url_normalised) and any(safe_regex_search(p, very_raw_url) for p in pattern)

# Function that uses regex search and returns False instead of None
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

    global_number_of_tech = 0

    for url, d in domains_dict.items():
        local_tech_results = {}
        local_number_of_tech = 0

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
                                if dictionary["signal_type"] == "header":
                                    search_key = dictionary["key"].lower()
                                else:
                                    search_key = dictionary["key"]
                                key_value = d[field_name].get(search_key)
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
            local_number_of_tech = len(local_tech_results)
        else:
            local_tech_results = { "No_tech_name" : {"confidence" : 0, "proof": ["Unable to reach website."]}}

        global_tech_results = global_tech_results | {url : local_tech_results}
        global_number_of_tech += local_number_of_tech

    return global_tech_results, global_number_of_tech
