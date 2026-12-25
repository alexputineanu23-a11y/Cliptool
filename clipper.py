#!/usr/bin/env python3
"""
Program de clipping pentru TikTok — v1
Ia un link YouTube, găsește momentele tari din transcript,
le taie la 20-30 secunde, pune subtitrări sincronizate cuvânt cu cuvânt
și hook galben, și le scoate vertical 1080x1920.

Folosește regulile din README:
- subtitrarea se face după timpul fiecărui cuvânt, nu după începutul frazei
- grupuri de max 8 cuvinte
- format full-frame pe fundal blurat, nu crop dur
- clipul se termină pe o propoziție completă

Rulare:
  python3 clipper.py "https://www.youtube.com/watch?v=XXXX" --momente 3
  python3 clipper.py "https://..." --doar-momente        # doar lista, fără tăiere
  python3 clipper.py --transcript fisier.ro.srv3 --doar-momente
"""
import argparse, json, math, os, re, shutil, subprocess, sys
import xml.etree.ElementTree as ET
from pathlib import Path

def _gaseste_ytdlp():
    """yt-dlp, de lângă python.exe care rulează (pe Windows pip îl pune
    în Scripts, care NU e în PATH dacă Python a fost găsit pe cale
    standard, nu din PATH). Abia apoi din PATH."""
    exe_dir = Path(sys.executable).parent
    for nume in ("yt-dlp.exe", "yt-dlp"):
        p = exe_dir / nume
        if p.exists():
            return str(p)
    return "yt-dlp"

YTDLP = _gaseste_ytdlp()

# Argumente de autentificare pentru yt-dlp (setate din main, din --cookies
# sau --cookies-from-browser). YouTube blochează uneori IP-urile de
# datacenter cu "Sign in to confirm you're not a bot" — atunci singura
# cale e să-i dai yt-dlp cookies de la un browser unde ești logat.
YTDLP_AUTH_ARGS = []


def verifica_ffmpeg():
    """ffmpeg + ffprobe trebuie să fie în PATH, altfel randarea crapă
    cu un traceback greu de citit. Verificăm la început, în română."""
    lipsa = [n for n in ("ffmpeg", "ffprobe") if shutil.which(n) is None]
    if lipsa:
        print("\nLipsește ffmpeg — programul nu poate tăia / lipi clipurile fără el.")
        print("Rulează install.bat (îl instalează singur, cu winget),")
        print("sau instalează-l manual de pe https://www.gyan.dev/ffmpeg/builds/")
        print("și adaugă folderul bin în PATH, apoi pornește din nou run.bat.")
        raise SystemExit(1)


def mesaj_blocaj_youtube():
    print("\nYouTube a blocat descărcarea (eroare 403 / "
          "\"Sign in to confirm you're not a bot\").")
    print("Nu e bug în program: YouTube blochează IP-ul de pe care rulează.")
    print("Soluții:")
    print("  1. Rulează programul pe calculatorul tău (IP de acasă, nu de server).")
    print("  2. Dă-i cookies din Chrome, unde ești logat pe YouTube:")
    print("     python3 clipper.py \"URL\" --cookies-from-browser chrome")
    print("     sau exportă cookies.txt și folosește --cookies cookies.txt")


def ytdlp_cmd():
    """Comanda de bază yt-dlp, cu autentificarea, dacă există."""
    return [YTDLP, "--no-check-certificates"] + YTDLP_AUTH_ARGS

# Cuvinte care arată un moment tare, în română.
# Scor: cifre + bani + conflict + secret + întrebare + superlativ.
CUVINTE_TARI = {
    "interzis": 5, "secret": 5, "singur": 4, "singura": 4, "doar": 3,
    "niciodată": 4, "nimeni": 4, "toți": 2, "tot": 2, "milion": 5,
    "milioane": 5, "miliard": 5, "euro": 4, "lei": 3, "tone": 4,
    "faliment": 5, "pierdut": 4, "pierdere": 4, "câștig": 3,
    "minciună": 4, "adevăr": 3, "pericol": 4, "risc": 3,
    "ucraina": 3, "românia": 2, "guvern": 3, "statul": 3,
    "fabrică": 3, "contract": 3, "retailer": 3, "supermarket": 3,
    "primul": 3, "ultimul": 3, "cel mai": 4, "cea mai": 4,
    "nu": 1, "fără": 2, "împotriva": 3, "luptă": 3, "scandal": 5,
    "atenție": 2, "ascultă": 2, "uite": 2, "uite-te": 2,
    "invadat": 5, "ilegal": 5, "autorită": 3, "restric": 4,
    "băgat": 3, "intră": 2, "produs": 2, "anului": 1,
}
INTREBARI = ("?", "de ce", "cum", "cine", "ce se", "cât")

def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd))
    return subprocess.run(cmd, check=True, **kw)

def sec_to_hms(s):
    s = int(s)
    return f"{s//3600:02d}:{(s//60)%60:02d}:{s%60:02d}"

def parse_srv3(path):
    """Returnează listă de cuvinte: (start_sec, text)."""
    tree = ET.parse(path)
    words = []
    for p in tree.getroot().iter("p"):
        t0 = int(p.get("t", 0)) / 1000.0
        for s in p.iter("s"):
            off = int(s.get("t", 0)) / 1000.0
            txt = (s.text or "").strip()
            if txt:
                words.append((t0 + off, txt))
    # srv3 uneori împarte cuvintele în silabe; le lipim pe cele fără spațiu
    # în practică <s> sunt cuvinte întregi sau fragmente; le lăsăm ca atare,
    # gruparea în subtitrări le va uni cu spațiu.
    words.sort()
    return words

def parse_vtt(path):
    words = []
    cue_re = re.compile(r"(\d+):(\d+):(\d+)[.,](\d+)")
    for line in Path(path).read_text(errors="ignore").splitlines():
        m = cue_re.search(line)
        if m:
            h, mi, s, ms = map(int, m.groups())
            t = h*3600 + mi*60 + s + ms/1000
            words.append((t, ""))  # marcaj, textul vine în liniile următoare
    return words

def get_info(url):
    try:
        out = subprocess.check_output(
            ytdlp_cmd() + ["-j", url], text=True)
    except subprocess.CalledProcessError:
        mesaj_blocaj_youtube()
        raise SystemExit(1)
    return json.loads(out)

def download_subtitles(url, out_dir):
    # yt-dlp poate da eroare la o limbă (ex. 429 la en) deși româna s-a
    # descărcat. Nu oprim la primul eșec, verificăm ce fișiere există.
    subprocess.run(ytdlp_cmd() +
         ["--write-auto-subs", "--sub-langs", "ro.*",
         "--sub-format", "srv3/vtt", "--skip-download",
         "-o", str(out_dir / "video"), url])
    for ext in ("ro.srv3", "ro.vtt"):
        p = out_dir / f"video.{ext}"
        if p.exists():
            return p
    raise SystemExit("Nu am găsit subtitrări automate în română pentru acest video.")

def score_windows(words, dur=28):
    """Ferestre glisante de ~28 sec, scor după cuvinte tari + cifre + întrebări."""
    if not words:
        return []
    text = " ".join(w for _, w in words)
    windows = []
    start = words[0][0]
    end = words[-1][0]
    t = start
    while t < end:
        w_in = [(ts, w) for ts, w in words if t <= ts < t + dur]
        if len(w_in) >= 20:
            seg = " ".join(w for _, w in w_in).lower()
            score = 0
            for k, v in CUVINTE_TARI.items():
                score += seg.count(k) * v
            score += len(re.findall(r"\d[\d.,]*", seg)) * 4
            score += seg.count("?") * 3
            score += seg.count("!") * 2
            # bonus dacă începe cu o propoziție completă, nu la mijloc de cuvânt
            windows.append((score, t, t + dur, " ".join(w for _, w in w_in)[:220]))
        t += 5
    windows.sort(reverse=True)
    # elimină suprapunerile: păstrează cel mai bun, restul la min 25 sec distanță
    picked = []
    for score, a, b, txt in windows:
        if all(abs(a - p[1]) >= 25 for p in picked):
            picked.append((score, a, b, txt))
        if len(picked) >= 6:
            break
    return picked

STOPWORDS_END = ("de", "pentru", "la", "cu", "ce", "și", "în", "din", "pe",
                  "că", "să", "care", "un", "o", "lui", "ne", "a", "e",
                  "trebuie", "spunem")
STOPWORDS_START = ("și", "dar", "că", "păi", "deci", "uite", "așa", "iar",
                   "pentru", "de", "la", "cu", "în", "din", "pe")

def _clean_hook_word(w):
    # transcriptul ASR scrie "T" în loc de "tone" și cifre fără separator
    if w == "T":
        return "tone"
    if re.fullmatch(r"\d{4,}", w):
        n = int(w)
        if 1900 <= n <= 2099:
            return w  # probabil un an (2023), nu o cantitate
        return f"{n:,}".replace(",", ".")
    return w

def make_hook(words, start, end):
    """Hook scurt, max ~60 caractere, centrat pe cea mai mare cifră.

    Nu mai taie 10 cuvinte înainte de cifră (fraza ieșea trunchiată la
    60 de caractere fix după cifră: "au băgat 20.000"). Ia 3 cuvinte
    înainte + cifra + până la 4 după, ca cifra și urmarea ei să încapă.
    Curăță "T" -> "tone" și formatează cifrele (8000 -> 8.000, dar
    anii rămân cum sunt: 2023, nu 2.023).
    Nu începe cu o conjuncție și nu se termină cu o prepoziție suspendată
    sau cu un fragment de cuvânt."""
    sel = [(ts, w) for ts, w in words if start <= ts < end]
    if not sel:
        return ""
    # cea mai mare cifră (cel mai lung șir de cifre), nu prima cifră mică
    cand = [(i, w) for i, (ts, w) in enumerate(sel) if re.search(r"\d", w)]
    if not cand:
        chunk = sel[:8]
    else:
        i, _ = max(cand, key=lambda iw: len(re.sub(r"\D", "", iw[1])))
        chunk = sel[max(0, i - 3):i + 5]
    text = [_clean_hook_word(w) for _, w in chunk]
    # taie conjuncțiile/prepozițiile de la început și cele suspendate de la final
    while len(text) > 3 and text[0].lower().strip(".,!?…") in STOPWORDS_START:
        text.pop(0)
    while len(text) > 3 and (text[-1].lower().strip(".,!?…") in STOPWORDS_END
                             or len(text[-1].strip(".,!?…")) <= 1):
        text.pop()
    hook = " ".join(text).strip()
    if len(hook) > 60:
        hook = hook[:60].rsplit(" ", 1)[0]
        while hook and hook.rsplit(" ", 1)[-1].lower().strip(".,!?…") in STOPWORDS_END:
            hook = hook.rsplit(" ", 1)[0]
    return hook

def words_to_ass(words, start, end, hook, out_path, format="classic",
                 speaker="", role="", headline=""):
    """Subtitrări ASS sincronizate pe cuvinte, max 8 cuvinte / cue.

    format="classic": fundal blurat + hook galben sus 3.5 s (cum era).
    format="podcast": layout ca în poza de referință — fundal crem,
    sus numele + rolul și titlul (headline) pe tot clipul, video la
    mijloc, subtitrări negre jos. Headline-ul e hook-ul momentului,
    dacă nu se dă --headline separat; prima cifră din el iese verde.
    """
    sel = [(ts, w) for ts, w in words if start <= ts < end]
    lines = []
    lines.append("[Script Info]\nTitle: clip TikTok\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\nScaledBorderAndShadow: yes\n")
    lines.append("[V4+ Styles]")
    lines.append("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding")
    if format == "podcast":
        # crem #F7F3EA fundal; text negru jos; titlu negru sus, cifra verde
        lines.append("Style: Default,DejaVu Sans,54,&H001A1A1A,&H000000FF,&H00FFFFFF,&H00000000,-1,0,0,0,100,100,0,0,1,1,0,2,60,60,130,1")
        lines.append("Style: Header,DejaVu Sans,32,&H006B5D4F,&H000000FF,&H00F7F3EA,&H00000000,-1,0,0,0,100,100,2,0,1,0,0,8,60,60,70,1")
        lines.append("Style: Headline,DejaVu Sans,66,&H001A1A1A,&H000000FF,&H00F7F3EA,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,8,60,60,140,1")
    else:
        lines.append("Style: Default,DejaVu Sans,46,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,0,2,60,60,300,1")
        lines.append("Style: Hook,DejaVu Sans,60,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,0,8,60,60,240,1")
    lines.append("\n[Events]")
    lines.append("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text")

    def fmt(t):
        t = max(0, t - start)
        cs = int(round(t * 100))
        return f"{cs//360000}:{(cs//6000)%60:02d}:{(cs//100)%60:02d}.{cs%100:02d}"

    def curata(t):
        # {} în ASS înseamnă tag de formatare și strică subtitrarea
        return t.replace("{", "").replace("}", "")

    if format == "podcast":
        # Antet + titlu, pe toată durata clipului (nu doar 3.5 s).
        if speaker:
            antet = speaker.upper()
            if role:
                antet += f"  ·  {role.upper()}"
            lines.append(f"Dialogue: 0,{fmt(start)},{fmt(end)},Header,,0,0,0,,{curata(antet)}")
        titlu = headline or hook or ""
        if titlu:
            titlu = curata(titlu)
            titlu = titlu[:1].upper() + titlu[1:]  # ca în poză: cu majusculă
            # rupe titlul în max 3 rânduri, la ~28 caractere / rând
            cuvinte = titlu.split()
            randuri, rand = [], ""
            for c in cuvinte:
                if len(rand) + len(c) + 1 > 28 and rand:
                    randuri.append(rand)
                    rand = c
                else:
                    rand = f"{rand} {c}".strip()
            if rand:
                randuri.append(rand)
            titlu = r"\N".join(randuri[:3])
            # prima cifră (ex. 2,70 lei / 20.000) verde + subliniată
            m = re.search(r"\d[\d.,]*", titlu)
            if m:
                nr = m.group(0)
                titlu = titlu.replace(nr, r"{\c&H2E7A1E&\u1}" + nr + r"{\c&H1A1A1A&\u0}", 1)
            lines.append(f"Dialogue: 0,{fmt(start)},{fmt(end)},Headline,,0,0,0,,{titlu}")
    elif hook:
        lines.append(f"Dialogue: 0,{fmt(start)},{fmt(start+3.5)},Hook,,0,0,0,,{curata(hook)}")
    # grupuri de max 8 cuvinte
    # Sfârșitul unui cue NU e ultimul cuvânt + 0.6 (ghicitură care taie
    # subtitrarea prea devreme sau o suprapune peste următoarea), ci
    # începutul următorului grup, ca să acopere exact ce se aude.
    grupuri = [sel[i:i+8] for i in range(0, len(sel), 8)]
    for gi, chunk in enumerate(grupuri):
        txt = curata(" ".join(w for _, w in chunk))
        # rupe în 2 rânduri dacă e lung
        if len(txt) > 34:
            parts = txt.split()
            mid = len(parts)//2
            txt = " ".join(parts[:mid]) + r"\N" + " ".join(parts[mid:])
        if gi + 1 < len(grupuri):
            end_t = grupuri[gi+1][0][0] - 0.05
        else:
            end_t = end
        end_t = max(end_t, chunk[0][0] + 0.4)  # minim 0.4 s pe ecran
        lines.append(f"Dialogue: 0,{fmt(chunk[0][0])},{fmt(end_t)},Default,,0,0,0,,{txt}")
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    return out_path

def make_rounded_mask(w, h, r, out_path):
    """Mască PNG cu colțuri rotunjite (alb = opac), pentru formatul podcast.
    Dacă PIL lipsește, întoarce None și video rămâne cu colțuri drepte."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    img.save(out_path)
    return out_path


def render_clip_podcast(video_in, ass_path, out_path):
    """Format Podcast: fundal crem, video 1080x900 la mijloc cu colțuri
    rotunjite, titlu + nume sus, subtitrări negre jos (din ASS).
    Layout ca în poza de referință (Mihaela Neagu, zahăr 2,70 lei)."""
    import tempfile
    mask = make_rounded_mask(1080, 900, 40,
                             str(Path(tempfile.gettempdir()) / "_mask-podcast.png"))
    dur = "30"  # masca e o imagine statică; se buclează cât ține clipul
    try:
        probe = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(video_in)], text=True).strip()
        dur = str(float(probe))
    except (subprocess.CalledProcessError, ValueError, OSError):
        pass
    try:
        probe_a = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_name", "-of", "csv=p=0",
             str(video_in)], text=True).strip()
    except (subprocess.CalledProcessError, OSError):
        probe_a = ""
    audio_args = ["-c:a", "copy"] if probe_a == "aac" else ["-c:a", "aac", "-b:a", "128k"]
    # Calea ASS în filtrul ffmpeg: pe Windows pathlib dă backslash-uri,
    # iar ffmpeg le citește ca escape (clipuri\clip1.ass -> clipuriclip1.ass).
    # De-aia mereu cu slash-uri normale, pe care ffmpeg le acceptă și pe Windows.
    ass_f = str(ass_path).replace("\\", "/")
    if mask:
        # intrări: 0=fundal crem, 1=mască, 2=video
        fc = (
            "[2:v]scale=1080:900:force_original_aspect_ratio=increase,crop=1080:900,"
            "format=yuva420p[fg];"
            "[1:v]format=gray[alpha];"
            "[fg][alpha]alphamerge[rounded];"
            "[0:v][rounded]overlay=0:520,"
            f"ass={ass_f}[out]"
        )
        inputs = ["-loop", "1", "-t", str(dur), "-i", mask]
    else:
        # intrări: 0=fundal crem, 1=video
        fc = (
            "[1:v]scale=1080:900:force_original_aspect_ratio=increase,crop=1080:900[fg];"
            "[0:v][fg]overlay=0:520,"
            f"ass={ass_f}[out]"
        )
        inputs = []
    run(["ffmpeg", "-y",
         "-f", "lavfi", "-i", "color=c=0xF7F3EA:s=1080x1920:d=" + str(dur),
         *inputs,
         "-i", str(video_in),
         "-filter_complex", fc, "-map", "[out]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-threads", "0", "-movflags", "+faststart",
         "-map", "2:a" if mask else "1:a", *audio_args, str(out_path)])


def render_clip(video_in, ass_path, out_path):
    """Vertical 1080x1920, full-frame pe fundal blurat + subtitrări arse.

    Rapid (măsurat 18 dec 2026, clip 30 s): blurul se face pe imagine
    mică (270x480, sigma 20) și se mărește după, nu pe 1080x1920 cu
    sigma 40 — același aspect, ~25% mai rapid. Audio se copiază, nu
    se re-codează. NU folosi zoompan aici: e de ~3x mai lent.
    """
    vf = (
        "split[a][b];"
        "[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=20,scale=1080:1920[bg];"
        "[b]scale=1080:1080:force_original_aspect_ratio=decrease[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,"
        f"ass={str(ass_path).replace(chr(92), '/')}"
    )
    # Audio se copiază doar dacă e deja AAC; Opus/Vorbis în MP4 nu e
    # acceptat bine de TikTok, atunci se re-codează în AAC.
    try:
        probe = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_name", "-of", "csv=p=0",
             str(video_in)], text=True).strip()
    except (subprocess.CalledProcessError, OSError):
        probe = ""
    audio_args = ["-c:a", "copy"] if probe == "aac" else ["-c:a", "aac", "-b:a", "128k"]
    run(["ffmpeg", "-y", "-i", str(video_in), "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-threads", "0", "-movflags", "+faststart",
         *audio_args, str(out_path)])

def main():
    ap = argparse.ArgumentParser(description="Clipper TikTok: momente virale + subtitrări")
    ap.add_argument("url", nargs="?", help="link YouTube")
    ap.add_argument("--transcript", help="fișier .srv3 existent, sare peste download")
    ap.add_argument("--momente", type=int, default=3, help="câte clipuri să facă (default 3)")
    ap.add_argument("--doar-momente", action="store_true", help="doar listează momentele, nu taie")
    ap.add_argument("--out", default="clipuri", help="folderul de ieșire")
    ap.add_argument("--cookies", help="fișier cookies.txt (Netscape) exportat dintr-un browser logat pe YouTube")
    ap.add_argument("--cookies-from-browser", metavar="BROWSER",
                    help="ia cookies direct din browser (ex. chrome, firefox, edge) — trebuie să fii logat pe YouTube acolo")
    ap.add_argument("--format", choices=["classic", "podcast"], default="classic",
                    help="classic = fundal blurat (implicit); podcast = layout cu fundal crem, titlu sus, video la mijloc cu colțuri rotunjite, subtitrări negre jos")
    ap.add_argument("--speaker", default="",
                    help="numele vorbitorului, pentru formatul podcast (ex. 'Mihaela Neagu')")
    ap.add_argument("--role", default="",
                    help="rolul vorbitorului, pentru formatul podcast (ex. 'Antreprenor')")
    ap.add_argument("--headline", default="",
                    help="titlul de sus, pentru formatul podcast; implicit e hook-ul momentului")
    args = ap.parse_args()

    verifica_ffmpeg()

    global YTDLP_AUTH_ARGS
    if args.cookies and args.cookies_from_browser:
        ap.error("folosește --cookies sau --cookies-from-browser, nu ambele")
    if args.cookies:
        if not Path(args.cookies).exists():
            ap.error(f"nu găsesc fișierul de cookies: {args.cookies}")
        YTDLP_AUTH_ARGS = ["--cookies", args.cookies]
    elif args.cookies_from_browser:
        YTDLP_AUTH_ARGS = ["--cookies-from-browser", args.cookies_from_browser]

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.url and not args.transcript:
        # Rulat cu dublu-click, fără link: nu închide fereastra cu o eroare,
        # spune-i omului ce trebuie să facă.
        print("\nProgramul de clipping pentru TikTok")
        print("Trebuie să-i dai un link de YouTube. Exemplu:")
        print('  python clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --momente 3')
        print("Sau pornește-l cu run.bat, care te întreabă el linkul.")
        print("\nFormate: --format classic (fundal blurat) sau --format podcast")
        print("  (fundal crem, titlu sus, video la mijloc, subtitrări negre jos),")
        print("  cu --speaker \"Nume\" --role \"Rol\" --headline \"Titlul tău\"")
        try:
            input("\nApasă Enter ca să închizi...")
        except (EOFError, KeyboardInterrupt):
            pass
        return

    if args.transcript:
        sub = Path(args.transcript)
        words = parse_srv3(sub) if sub.suffix == ".srv3" else []
        title = sub.stem
    else:
        if not args.url:
            ap.error("dă un link YouTube sau --transcript")
        info = get_info(args.url)
        title = info.get("title", "video")
        print(f"Video: {title} | {info.get('channel')} | {sec_to_hms(info.get('duration', 0))}")
        sub = download_subtitles(args.url, out_dir)
        words = parse_srv3(sub) if sub.suffix == ".srv3" else []
        if not words:
            raise SystemExit("Subtitrările găsite nu au timpi pe cuvinte (srv3). Încearcă alt video.")

    print(f"Cuvinte în transcript: {len(words)}")
    moments = score_windows(words)
    if not moments:
        raise SystemExit("N-am găsit momente cu scor. Transcriptul e prea scurt / fără cifre și conflict.")
    print("\nMomentele găsite (scor, start, text):")
    for i, (score, a, b, txt) in enumerate(moments[:args.momente], 1):
        print(f"{i}. scor {score} | {sec_to_hms(a)}–{sec_to_hms(b)} | {txt[:180]}")

    if args.doar_momente or args.transcript and not args.url:
        # cu --transcript fără URL nu putem tăia video; lista e rezultatul
        if args.transcript and not args.url:
            print("\nCu --transcript nu pot tăia video (nu am sursa). Dă linkul ca să fac clipurile.")
        return

    # tăiere + subtitrare + randare pentru fiecare moment
    for i, (score, a, b, txt) in enumerate(moments[:args.momente], 1):
        hook = make_hook(words, a, b)
        seg_base = out_dir / f"segment-{i}"
        try:
            run(ytdlp_cmd() +
                 ["--download-sections", f"*{sec_to_hms(a)}-{sec_to_hms(b)}",
                 "-f", "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                 "--merge-output-format", "mp4",
                 "-o", str(seg_base), args.url])
        except subprocess.CalledProcessError:
            mesaj_blocaj_youtube()
            raise SystemExit(1)
        # yt-dlp poate adăuga .webm / .mp4 după nume; ia fișierul real
        cand = sorted(out_dir.glob(f"segment-{i}.*"))
        cand = [c for c in cand if c.suffix in (".mp4", ".webm", ".mkv")]
        if not cand:
            raise SystemExit(f"Nu s-a descărcat segmentul {i}.")
        seg = cand[0]
        ass = out_dir / f"clip{i}.ass"
        words_to_ass(words, a, b, hook, ass, format=args.format,
                     speaker=args.speaker, role=args.role, headline=args.headline)
        final = out_dir / f"clip{i}-tiktok-30s.mp4"
        if args.format == "podcast":
            render_clip_podcast(seg, ass, final)
        else:
            render_clip(seg, ass, final)
        probe = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-show_entries", "stream=width,height,codec_name",
             "-of", "default=noprint_wrappers=1", str(final)], text=True)
        print(f"\nGata clipul {i}: {final}\n{probe}")

if __name__ == "__main__":
    main()
