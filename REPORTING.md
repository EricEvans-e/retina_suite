# Reporting Notes

This document describes the current report outputs, PDF behavior, and the recommended debugging flow for `retina_suite`.

## Output Layout

Each `run` or `batch` creates a directory under:

```text
outputs/{run_id}/
```

Important files:

- `outputs/{run_id}/run.log`
- `outputs/{run_id}/batch_summary.csv`
- `outputs/{run_id}/{case_id}/result.json`
- `outputs/{run_id}/{case_id}/summary.csv`
- `outputs/{run_id}/{case_id}/report.md`
- `outputs/{run_id}/{case_id}/report.pdf`
- `outputs/{run_id}/{case_id}/artifacts/...`

## Report Types

### `result.json`

The most complete machine-readable output. It contains:

- case metadata
- module results
- the overall conclusion
- generated file paths

### `summary.csv`

A compact per-case summary table. It is intended for quick inspection or batch aggregation.

### `report.md`

The editable intermediate report. Use it when:

- you want to inspect the text output in an editor
- you want to post-process the report
- you want a source format before PDF generation

### `report.pdf`

The presentation-oriented output. Use it when:

- you need a portable report for review
- you need a single deliverable file
- you want images and tables embedded together

## Current PDF Behavior

- The preferred path is a rich PDF rendered by `reportlab`.
- The rich PDF includes a cover page, case summary, execution tables, module metrics, artifact tables, and embedded images.
- To avoid board-specific Chinese font issues, the current PDF content is generated in English.
- If rich rendering fails, the system falls back to a minimal text-only PDF so that `run` and `batch` do not stop.
- If you need images inside the PDF, the run must stay on the rich path instead of the fallback path.

## Image Embedding Requirements

All of the following must be true:

- `reportlab` is installed
- `reports.pdf: true`
- `reports.embed_images: true`
- the corresponding image artifacts were generated successfully
- `run.log` contains `Rich PDF render succeeded ...`

If `run.log` contains `Rich PDF render failed ...`, then the generated PDF is the fallback PDF and will not contain images by design.

If `run.log` contains `embed_images=False`, then the current config disabled image embedding for the rich PDF path.

## Logging

Every `run` or `batch` creates:

```text
outputs/{run_id}/run.log
```

This file records:

- module execution
- report generation
- rich PDF render start/success/failure
- fallback PDF writes
- exception traces relevant to report generation

## Recommended PDF Debugging Flow

1. Check `outputs/{run_id}/run.log`.
2. Find `Starting rich PDF render ...`.
3. Confirm whether the next key line is `Rich PDF render succeeded ...` or `Rich PDF render failed ...`.
4. If rich render succeeded but images are still missing, verify the image artifact files exist under `outputs/{run_id}/{case_id}/artifacts/`.
5. If rich render failed, fix the logged exception first; otherwise the renderer will always fall back to a text-only PDF.

## Notes For Future Changes

- Keep `result.json` as the primary structured source of truth.
- Keep PDF rendering resilient: report failures should not abort the full batch.
- When adding a new model, expose concise scalar metrics and image artifacts so the report can display it consistently.
- If Chinese PDF output is required later, add an explicit font registration strategy and validate it on the target board before switching away from the English fallback-safe path.
