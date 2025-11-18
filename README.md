# Court Collective Rule Data Pipeline

Automates the collection of Israeli court grid results and their linked PDF documents while imitating a real user. Selenium drives Chrome to traverse the "class action" search portal, exports visible grid rows, and parallelizes document rendering via NGCS viewer APIs. Resumable state tracking, link status persistence, and human-like timing help the pipeline survive long overnight runs without being blocked.

## Highlights

- **Human-aware navigation** – `CourtNavigator`, `SessionManager`, and `human_behavior.py` randomize timing, scrolling, mouse motion, and warm-up browsing so each request resembles a real visitor.
- **Adaptive search windows** – `CourtDataProcessor` sweeps through configurable date slices using `CourtSearch`, resuming from `pipeline_state.json` when a previous run stopped mid-iteration.
- **Grid capture & export** – `CourtGridExtractor` and `GridExcelHandler` pull structured ag-Grid data straight from the page’s JS state and persist multi-page results to Excel.
- **Reliable document downloads** – `LinkExtractor`, `DocumentHandler`, and `DownloadManager` monitor every document link, requeue failures, validate PDFs, and keep a durable audit trail in `links_status.json`.
- **Safety rails** – Pagination caps, animated wait helpers, and strict link tracking prevent runaway scraping and make failures diagnosable through structured logging.

## Repository map

| File/Folder | Purpose |
| --- | --- |
| `main.py` | CLI entry point that orchestrates the end-to-end pipeline (`CourtDataProcessor`). |
| `navigator.py` | Boots Chrome with stealth options, visits the court portal, and keeps sessions alive. |
| `search.py` | Ensures the search form is ready, types realistic date ranges, and triggers queries. |
| `grid_scroller.py`, `export_grid.py` | Scroll virtualized ag-Grid views, extract row data, and write Excel snapshots. |
| `export_links.py`, `document_handler.py`, `download_manager.py` | Track document links, trigger downloads, render NGCS images into PDFs, and verify outputs. |
| `link_status.py`, `state_manager.py` | Persist long-running context so retries and resumptions pick up where they left off. |
| `human_behavior.py`, `session_manager.py` | Shared utilities that sprinkle human delays, typos, and browsing patterns throughout the pipeline. |
| `docs/`, `logs/`, `downloads/` | Documentation stubs, rotating log files, and raw/processed downloads (ignored from git). |

## Requirements

- Python 3.11+ (3.12/3.13 ready – see `requirements.txt`).
- Google Chrome desktop build installed locally.
- Windows, macOS, or Linux with the ability to run Chrome; ChromeDriver is auto-managed by `webdriver-manager` unless you pin `chromedriver_path` in `config.py`.
- Network access to `https://www.court.gov.il/`.

Install dependencies once per virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

## Configuration quick reference (`config.py`)

| Key | Description |
| --- | --- |
| `url` | Entry point for the court sitemap; leave as default unless the portal moves. |
| `headless` | Run Chrome headless when `True`; keep `False` while tuning automation. |
| `chromedriver_path` | Optional absolute path to a specific ChromeDriver binary. |
| `downloads_dir` | Root folder for all downloads (raw + `processed/`). |
| `default_days_back` | Size of the first search window; later iterations walk backwards weekly. |
| `state_file` | Path (relative or absolute) for `PipelineStateManager` checkpoints. |
| `document_retry_rounds` | Extra attempts per page for failed document links. |
| `download_pause_*`, `typing_*` | Timing envelopes used by human-behavior helpers. |
| `strict_download_mode` | Only mark links downloaded if a validated file path exists. |
| `temp_download_extensions` | Override list if your browser uses different partial-download suffixes. |

Adjust values, then re-run the scraper; no rebuild needed.

## Running the scraper

```powershell
python main.py [--debug] [--quiet] [--reset-links]
```

- `--debug` / `--quiet` switch the logger verbosity via `logger.set_*_mode`.
- `--reset-links` purges `links_status.json` so every document is eligible again.
- By default, the CLI blocks until the pipeline finishes or errors; press `Ctrl+C` to abort gracefully.

### What happens during a run

1. **Warm-up & navigation** – Chrome opens, mimics ambient browsing, and lands on the class action notepad page.
2. **Date window selection** – `CourtSearch` sets start/end dates (sliding windows after the first iteration).
3. **Grid harvesting** – ag-Grid rows are expanded, scrolled, and appended to the in-memory extraction buffer.
4. **Link extraction & queueing** – Every document trigger on the page is mapped to a durable ID and filtered through `LinkStatusTracker` to skip previously downloaded PDFs.
5. **Document rendering** – For each link, a viewer tab opens, NGCS `GetAllImages` segments are fetched via HTTP, and `img2pdf` stitches them into validated PDFs under `downloads/processed/`.
6. **State checkpointing** – Active iteration metadata is persisted so a crash or power loss can resume without reprocessing earlier windows.
7. **Export** – After exhausting pagination (or hitting `MAX_PAGES`), the aggregated grid data is written to `downloads/<timestamped>.xlsx`.

## Outputs and artifacts

- **Downloads** – Raw render files appear in `downloads/` and are copied to `downloads/processed/` once validated. File names include the document link ID for traceability.
- **Excel exports** – Multi-page grid dumps are timestamped by `format_date_range_for_filename` and saved alongside the downloads.
- **State** – `pipeline_state.json` captures the current iteration, offsets, and run date. Delete it to force a clean sweep.
- **Link ledger** – `links_status.json` records attempts, last errors, file metadata, and ensures idempotent runs.
- **Logs** – Console output mirrors the `logs/` directory (one log file per day when file logging is enabled).

## Testing and verification

Lightweight smoke tests live in `test_human_behavior.py` for the humanizing helper functions. Run them whenever you tweak timing logic:

```powershell
python test_human_behavior.py
```

For more extensive validation, dry-run the scraper behind a VPN or staging environment and monitor `logs/` for `Unauthorized activity` warnings.

## Troubleshooting tips

- **Chrome version mismatch** – If Selenium fails with `SessionNotCreated`, set `chromedriver_path` to a matching driver or update Chrome.
- **Unauthorized activity page** – The navigator automatically reloads when the Hebrew banner appears, but repeated blocks usually mean your cadence is too fast; increase `download_pause_*`.
- **Captcha in viewer** – Captcha panels cause the document handler to mark the link as failed; rerun after manual intervention or skip those IDs.
- **Lingering temp files** – Update `CONFIG['temp_download_extensions']` when using non-Chrome browsers so `DownloadManager` ignores the right partial files.

## Contributing

1. Format code with the built-in style (default `black`-compatible spacing).
2. Keep new modules self-documented with docstrings and log messages.
3. When altering automation flows, update this README plus any relevant helper docs under `docs/`.
4. Validate locally, commit with a descriptive message, then push to `main` (the repo serves as the canonical source of truth).
