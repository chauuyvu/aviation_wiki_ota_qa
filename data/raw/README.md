# Raw Aviation & OTA Data Directory

Place your real raw data files for **Vietjet Air** and **Sun PhuQuoc Airways** into the subfolders below:

| Subfolder | Expected Source | Target Volume | Supported Formats |
|---|---|---|---|
| `data/raw/policies/` | Airline policy records | 300 records | `.csv`, `.json`, `.jsonl`, `.xlsx` |
| `data/raw/faq/` | Customer FAQ question-answer pairs | 100 questions | `.csv`, `.json`, `.jsonl`, `.xlsx` |
| `data/raw/crawled/` | Crawled official airline web pages | To be measured automatically | `.html`, `.md`, `.txt`, `.json` |

Once your raw files are placed here, the Phase 2 ingestion & volume-profiling pipeline will parse, validate, measure exact corpus volume (documents, tokens, chunks per airline), and populate the Aviation Semantic Tree (C1), Wiki Knowledge Base (C2), and Benchmark Suite (C4).
