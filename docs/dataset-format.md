# JXAI Dataset Format Specification

JX Research Engine generates two independent data products:
1. `knowledge_corpus`: Grounded technical documentation and architectural references.
2. `instruction_dataset`: Q&A, code generation, debugging, and UI/UX engineering tasks.

## License Segregation
Only examples with `license_category == "training_eligible"` (MIT, Apache-2.0, BSD-2/3-Clause, ISC, CC0-1.0, CC-BY-4.0, etc.) and `approved_for_export == true` are included in training exports. Copyleft (`retrieval_only`), `restricted`, and `unknown_license` content are blocked unless explicitly overridden by an audited human approval.

## Export Formats
- **JSONL** (`data.jsonl`): One JSON object per line with `id`, `split` (`train`/`val`/`test`), `example_type`, `domain_code`, `prompt`, `completion`, `source_url`, `license_category`, `quality_score`, `generation_trace`.
- **Parquet** (`data.parquet`): Zstd-compressed Apache Parquet table with identical typed columns.
- **Manifest** (`manifest.json`): Artifact URIs, per-file SHA-256 checksums, combined SHA-256, split counts, and publisher audit metadata.
