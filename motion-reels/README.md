# Motion reel preview

Remotion renders the React and CSS composition at 1080×1920 and 30 fps. The Hindi
Kokoro voice runs on CPU. FFmpeg normalizes the narration, and each caption
phrase uses its synthesized audio duration. The highlight sweeps through the
caption words between phrase boundaries.

Use Python 3.12, Node 22+, FFmpeg, and Chromium. Install the CPU build of PyTorch
first to avoid a GPU dependency on hosted runners:

```sh
python -m pip install 'torch==2.7.1' --index-url https://download.pytorch.org/whl/cpu
python -m pip install 'kokoro==0.9.4' 'transformers<5' soundfile Pillow
npm ci
python prepare.py
npm run render
```

The sample's conversion demonstration uses a fictional DOCX meeting agenda
tested with MarkItDown. Its format support and scanned-PDF caveat are backed by
[Microsoft's documentation](https://github.com/microsoft/markitdown/tree/main#readme)
and the [OCR extension documentation](https://github.com/microsoft/markitdown/tree/main/packages/markitdown-ocr).

The animation, document cards, gradients, and file-type badges are original.
The Markdown mark is CC0; its license is in `public/LICENSE.markdown-mark`.
The [Kokoro model and Hindi voice](https://huggingface.co/hexgrad/Kokoro-82M)
are distributed under Apache 2.0. The [Remotion Free License](https://www.remotion.dev/docs/license/pricing)
allows commercial automation for eligible individuals and teams.

## Five-reel review batch

```sh
python batch.py --output out/review brief-1.json brief-2.json brief-3.json brief-4.json brief-5.json
```

Each brief uses the sample's JSON shape. Use a `steps` scene with a `panelLabel`
and up to three `cards` with `icon`, `title`, and `detail` to illustrate any
tool. A `cta` scene takes an `action`. Keep a source URL for every factual
claim, and validate the claim against that source before including it. The batch
rejects repeated topics and identical scripts within the batch and repeated topic
files already present in the output folder. Source URL validation does not
replace factual review. The review command only renders local MP4s.

## Narration and drafting

New drafts follow six beats: curiosity hook, what the tool does, how to use it,
concrete result, free terms or limitations, and a useful CTA. To draft locally:

```sh
python draft.py verified-evidence.json brief.json --model YOUR_LOCAL_MODEL
python prepare.py brief.json
npm run render
```

The evidence JSON uses the same shape as `script.json`'s `editorial` object.
Its claims list includes `beat`, `statement` and the inspected HTTPS `source`
for each claim. The local model drafts from that evidence. Compare draft claims
to the evidence before publishing. The validator checks coverage and references;
it cannot independently prove that generated narration is true.

Kokoro `hm_psi` is the default local voice. Scripts use Devanagari for delivery
and Roman text for captions, commands and filenames. The renderer applies a
pronunciation dictionary, varied speeds by beat, shorter gaps, and edge-only
silence trimming. Scene and phrase timing is rebuilt from the audio; the
word highlight advances visually within each phrase. No network speech API is
used. Existing pair-form speech entries remain supported.

## Platform review assets

After rendering, a review batch creates separate YouTube, Instagram, and Facebook
metadata and cover files. A brief can include `trend_evidence` with `keyword`, HTTPS `source`, and
`observed_at` for each manually verified trend. The renderer records the
evidence and uses the terms in YouTube tags; collection and verification are
separate from asset rendering.
Five reviewed topics map to fifteen approval-pending entries at 09:00, 12:00,
15:00, 18:00 and 21:00 IST on the requested review date (`--date YYYY-MM-DD`).
Local output is not published.

`publishing_state.py` supplies a persistent per-account, per-platform reservation
and result ledger for future API adapters. An ambiguous result stays pending for
reconciliation; an API client must confirm a remote ID before marking success.
No live adapter uses this ledger yet.

## KATARIA VERSE review runs

```sh
python daily_review.py --output out/daily --plan-only
python daily_review.py --output out/daily
```

The daily review selects five distinct source-backed briefs, matches their
tool names against Google Trends India's public RSS, and records the observed
keywords and time. A brief with no matching trend remains evergreen. A
failed feed is recorded and falls back to reviewed evergreen briefs. The
starter catalog contains five reels. Replenish it with source-reviewed briefs
before future runs; the planner stops when fewer than five fresh topics remain.

On a persistent runner, keep the same output directory to retain topic, script
and retry history. The fork's manual GitHub workflow also offers a
`five-reel-batch` mode that exports one review artifact. GitHub-hosted runs
start on fresh runners, so that mode does not share cross-run duplicate
history. No scheduled workflow or automated publishing is enabled. Slot
manifests are review data, with one entry per platform at each IST time.

## KATARIA VERSE external dispatch (disabled)

The separate workflow `kataria-verse-dispatch.yml` only declares
`workflow_dispatch`. Its `test` mode renders five approval-only videos.
Its `slot` mode requires the repository variable
`KV_EXTERNAL_DISPATCH_ENABLED=true`, validates the current run's IST slot,
and generates one review video at that slot. It never posts to social media.

After approval, first register the workflow on the repository's default
branch. Keep the scheduler and the workflow variable disabled while reviewing.
The cron-job.org request configuration is:

- Timezone: `Asia/Kolkata`.
- Schedule: `0 9,12,15,18,21 * * *`.
- Method: `POST`.
- Target: `https://api.github.com/repos/Jaid0786/purffle-shorts/actions/workflows/kataria-verse-dispatch.yml/dispatches`.
- JSON body: `{"ref":"main","inputs":{"mode":"slot"}}`.
- Headers: `Content-Type: application/json`, `Accept: application/vnd.github+json`,
  and a dedicated repository-scoped GitHub authorization token with Actions
  write permission. Enter that token in the scheduler's authorization header
  only. No existing automation token is required or reused.

The first eligible slot freezes five choices made from Google Trends India
matches and public release metadata from the allowlisted official GitHub
projects. Releases must be at most 45 days old. The planner also checks
recent Hacker News discussion through Algolia and only counts a discussion if
its submitted URL exactly matches the official release. A release alone is a
news signal, while a Google Trends India match or a qualifying discussion is
separate evidence of interest. Unavailable sources are recorded per feed.
Release variants name their upstream release and pair it with the
existing source-verified demo. They do not claim release-note features.
Unmatched topics remain evergreen. If fewer than five distinct source-backed
candidates are available, stop and surface the shortage.

The slot job uses a separate Git branch, `kv-render-state`, to retain daily
briefs and completed slot receipts across fresh runners. It never pushes to
main or the review branch. Completed slots are skipped. A slot artifact is
marked complete only after upload. Remotion transient failures get one retry.
There is no internal cron or publishing step in this workflow.

### YouTube OAuth verification

Use a dedicated Google Cloud project and select the KATARIA VERSE channel when
granting `youtube.readonly` and `youtube.upload`. Store the OAuth client ID,
client secret and refresh token in GitHub Actions secrets
`KV_YOUTUBE_CLIENT_ID`, `KV_YOUTUBE_CLIENT_SECRET` and
`KV_YOUTUBE_REFRESH_TOKEN`. Set the reviewed channel's canonical ID in the
repository variable `KV_YOUTUBE_CHANNEL_ID`. The manual `youtube-check` mode
refreshes the grant, checks both scopes and requires the authenticated channel
to match that ID. It never calls the upload endpoint. The external scheduler
uses `slot`, which does not receive the YouTube credentials.
