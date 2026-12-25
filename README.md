# ClipTool

Turn long videos into short vertical clips, ready for TikTok and Facebook.

Give it a YouTube link and it:
1. downloads the Romanian auto-subtitles (srv3, with word-level timings),
2. finds the strongest moments — numbers, money, conflict, secrets, questions,
3. cuts them to about 30 seconds, ending on a complete sentence,
4. burns word-synced Romanian subtitles plus a yellow hook on top,
5. exports vertical video, 1080×1920, full-frame over a blurred background.

[Versiunea în română](README.ro.md)

## Why this exists

Most clipping tools are paid and built for English. Romanian creators get
wrong subtitles or none at all, and end up cutting everything by hand.
ClipTool fills that gap: free, open source, and built around Romanian
speech — subtitles follow each word's own timestamp, hooks are built around
the biggest number in the moment, and the whole layout is made for
Romanian podcasts, interviews and streams.

## Requirements

- **Python 3.11 or 3.12** — https://www.python.org/downloads/
  (on Windows, tick "Add Python to PATH" during install)
- **ffmpeg** in PATH — https://www.gyan.dev/ffmpeg/builds/
  (on Windows, `install.bat` installs it for you with winget)
- pip packages from `requirements.txt` (`yt-dlp`, `youtube-transcript-api`, `pillow`)

## Quick start — Windows

1. Download this repo as a ZIP and extract it.
2. Double-click **`install.bat`** once: it installs the dependencies and
   ffmpeg if it's missing.
3. Double-click **`run.bat`**: it asks for the YouTube link, how many
   clips you want, and the format (classic / podcast).

If `run.bat` says it can't find Python even though you installed it, close
the window and open a new one (the old PATH doesn't see it yet). If it
still can't find it, reinstall Python with "Add Python to PATH" ticked.

## Quick start — Linux / macOS

```bash
pip install -r requirements.txt
python3 clipper.py "https://www.youtube.com/watch?v=XXXX" --momente 3
```

Or use `./run.sh`, which prefers a local `.venv` if you have one.

## Usage

List the moments only, without cutting:

```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --doar-momente
```

3 finished clips, ready for TikTok:

```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --momente 3
```

5 clips, into another folder:

```bash
python3 clipper.py "https://www.youtube.com/watch?v=XXXX" --momente 5 --out clipuri-mele
```

Test with an already downloaded transcript:

```bash
python3 clipper.py --transcript video.ro.srv3 --doar-momente
```

## Formats

**classic** (default): full-frame 9:16 crop over a blurred background,
yellow hook at the top for the first 3.5 seconds, white subtitles with
gold keywords.

**podcast**: cream background, speaker name + role and the moment's title
at the top for the whole clip, video in the middle with rounded corners,
black subtitles at the bottom. The title is the moment's hook unless you
give your own.

```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --momente 3 \
  --format podcast --speaker "Mihaela Neagu" --role "Antreprenor"
```

With your own title:

```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --momente 1 \
  --format podcast --speaker "Mihaela Neagu" --role "Antreprenor" \
  --headline "Zahăr la 2,70 lei pe raft. Cine plătește diferența?"
```

Without `--speaker` / `--role` there is no header, and without
`--headline` the title is the automatically generated hook.

## How it picks the moments

The score is in `CUVINTE_TARI` in `clipper.py`: numbers, money, conflict,
secrets, questions and superlatives in Romanian. Add words from your own
niche there (for business: "profit", "datorie", "investiție") and the
program will look for them first. Always check the list with
`--doar-momente` before cutting — a moment can score high on words and
still be garbled in the transcript.

Subtitles are grouped in cues of max 8 words. A cue ends when the next
cue's first word starts — never at the last word + 0.6 s, which cuts
subtitles early or overlaps them.

## YouTube sometimes blocks downloads (error 403)

YouTube sometimes answers with `HTTP Error 403` and "Sign in to confirm
you're not a bot". This is not a bug in the program: YouTube blocks
datacenter/server IPs and asks for sign-in. Two ways around it:

1. **Run the program on your own computer.** A home IP is usually not
   blocked at all — the normal command works first try.
2. **Give it cookies from a browser where you are logged in to YouTube:**

```bash
python3 clipper.py "https://www.youtube.com/watch?v=XXXX" --momente 4 --cookies-from-browser chrome
```

`firefox` and `edge` work too. Close the browser first, otherwise yt-dlp
can't read its cookie database. Or export cookies to a file (with the
"Get cookies.txt" extension) and use `--cookies cookies.txt`.

## What it doesn't do yet

- It doesn't post to TikTok by itself — posting stays manual (TikTok
  Studio or a scheduler), after you approve the clip and the caption.
- No AI voice-over — narration can be added later (e.g. ElevenLabs).
- The score is text-based, not voice emotion. If a moment is strong in
  tone but weak in words, it won't be caught — that's why you check the
  list before cutting.

## Example run

On "Agrostrategia, TVR 1, 11.03.2024" (sugar factory owner Mihaela Neagu),
the program found, on its own, in the top results:

1. **09:27–09:55, score 51** — 20,000 tonnes of forbidden sugar.
   Hook: "acum au băgat 20.000 de tone aici"
2. **21:37–22:05, score 43** — first sugar of the year, price 41€, western
   factories selling at 900€. Weak hook because of a garbled transcript —
   check it by hand before cutting.
3. **23:12–23:40, score 36** — the 8,000 t retailer contract.
   Hook: "un contract de 8.000 de tone pentru 2023"
4. **18:42–19:10, score 31** — 50 million euros for farmers.
   Hook: "sfecla de zahăr 50 de milioane de euro"

## License

MIT — see [LICENSE](LICENSE).
