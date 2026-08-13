# Debate topics

## Main issues with current implementation

- Initially checked noisy-OR results as `local_confidence >= 0.5` which was wrong, since `local_confidence` holds the complement of how confident the crawler is of a technology. The main two bugs were strong signals to be classified as low confidence and for a domain with the actual technology to be ignored, whereas one with low confidence to be added to the results.

- HTTP headers are case-insensitive, but transforming headers to a dictionary for processing in Python loses this trait. CF-Ray was not the same as CF-RAY, so normalising the string was needed.

- One single wrong entry in rules.yaml causes the whole program to not run. None of the technologies will be parsed, even if just one is written wrong. A proper fix would be to load each technology one by one and check for any problems in the syntax, which can be caught as exceptions.

- The original regex checked external links that contained a certain text, wp-content for example, so I have added same-origin checks to make sure the technology is actually found on the website, not a foreign one.

- Some 403/404 pages are useful, while others were not. I had to distinguish between them. As a bonus, after scouting, certain cookies would still appear even if access was refused or page was not found, which led me to finding the technology without ever accessing the actual page.

- One limitation is the web crawler mostly keeps a temporal snapshot, certain websites had technologies, and at another rerun some were not able to be found. A fix would be periodic re-crawling, with comparisons between collected data at certain times.

## Scaling the solution to millions of domains

Currently my solution stores all data it receives in its memory, in a dictionary. At the current scale of 200 pages, the impact isn't significant. Scaling up to millions of domains, the host would run out of RAM to hold the data, approximately 400GB of data for 2 million websites. The main fix is writing on the disk, incrementally, each result instead of having everything hosted dynamically by the script.

As for time, the crawler currently allows 10 outbound connections, with `Semaphore(10)`. For a single wave of requests, for 2 million domains, the program would need around 55 hours. Since the program currently does separate waves, the program would require a week to run through all domains. Main fix would be to increase concurrency to a higher number, but with regards to the OS file descriptors, and network bandwidth.

Scaling would require more machines, to run batches of the given websites. Checkpoints would be needed in case crashes, power or network outages cause complete halt of the programs. Thus, writing incrementally to a database is the safest choice. Data should be saved as one JSONL file, with one JSON object per line, or Parquet files for each machine.

## Technology discovery

The main source of technology discovery could be crowdsourced or community fingerprints. For my project, for example, I have used publicly available fingerprint data as an initial reference for the rules.

Another way of obtaining new technologies is discovery in clusters, observing recurring patterns across unrelated domains. Patterns that repeat often across domains, but don't match a known technology, become candidates worth investigating.

Large language models can assist with technology discovery and propose a hypothesis. The main drawback is that models are prone to false patterns or hallucinations, which could be unreliable as a final source. Thus, human verification is a must as a last step of this pipeline. Humans will have to validate against real data before promoting a rule to production in order to preserve accuracy. I have used human verification for this project, where I have scouted out domains that had a certain technology in the result section. This led to observing missing technologies and fixing regex patterns that were wrong.
