# Programul meu de clipping pentru TikTok

Program Python care, dintr-un link YouTube:
1. ia subtitrările automate în română (srv3, cu timpi pe cuvinte)
2. caută momentele tari — cifre, bani, conflict, secret, întrebări
3. le taie la ~30 de secunde, pe propoziție completă
4. pune subtitrări sincronizate cuvânt cu cuvânt + hook galben sus
5. scoate clip vertical 1080×1920, full-frame pe fundal blurat

[English version](README.md)

## Ce ai nevoie (pe PC-ul tău cu Windows)

1. **Python 3.11 sau 3.12** de pe https://www.python.org/downloads/
   (bifează „Add Python to PATH” la instalare)
2. Dezarhivezi zip-ul, dai dublu-click pe **`install.bat`** o singură dată:
   îți pune dependințele (`yt-dlp` etc.) și, dacă lipsește, **îți instalează
   singur și ffmpeg** (cu winget). Apoi pornești cu **`run.bat`**, care te
   întreabă linkul, câte clipuri vrei și formatul (classic / podcast).
3. Dacă `run.bat` zice că nu găsește Python deși îl ai instalat, închide
   fereastra și deschide una nouă (PATH-ul vechi nu-l vede). Dacă tot nu-l
   găsește, reinstalează Python cu „Add Python to PATH” bifat.

## Cum îl rulezi

Doar lista de momente, fără tăiere:
```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --doar-momente
```

3 clipuri complete, gata de TikTok:
```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --momente 3
```

5 clipuri, în alt folder:
```bash
python3 clipper.py "https://www.youtube.com/watch?v=XXXX" --momente 5 --out clipuri-mele
```

Test cu un transcript deja descărcat:
```bash
python3 clipper.py --transcript video.ro.srv3 --doar-momente
```

Pe Linux / macOS: `pip install -r requirements.txt`, apoi aceleași comenzi
cu `python3 clipper.py`, sau `./run.sh`.

## Formatul Podcast

Când selectezi montajul **Podcast**, clipul iese cu fundal crem, sus numele
+ rolul vorbitorului și titlul momentului (prima cifră verde și
subliniată), video la mijloc cu colțuri rotunjite, subtitrări negre jos.
Titlul e hook-ul momentului, dacă nu dai altul.

```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --momente 3 \
  --format podcast --speaker "Mihaela Neagu" --role "Antreprenor"
```

Cu titlu ales de tine:

```bash
python3 clipper.py "https://www.youtube.com/watch?v=9lzQ1Ztkq30" --momente 1 \
  --format podcast --speaker "Mihaela Neagu" --role "Antreprenor" \
  --headline "Zahăr la 2,70 lei pe raft. Cine plătește diferența?"
```

Fără `--speaker` / `--role` nu apare antetul, iar fără `--headline` titlul
e hook-ul generat automat. Formatul clasic (fundal blurat + hook galben)
rămâne cel implicit, fără `--format`.

## Cum alege momentele

Scorul e în `CUVINTE_TARI` din `clipper.py`. Adaugă acolo cuvinte din nișa ta
(de exemplu, pentru business: „profit”, „datorie”, „investiție”) și
programul le va căuta primul. Verifică mereu lista cu `--doar-momente`
înainte de tăiere — un moment poate avea scor mare pe cuvinte și totuși
să fie garblat în transcript.

Subtitrările se grupează în cue-uri de max 8 cuvinte. Un cue se termină
când începe primul cuvânt din cue-ul următor — niciodată la ultimul cuvânt
+ 0,6 s, care taie subtitrarea prea devreme sau o suprapune peste
următoarea.

## Atenție: YouTube blochează uneori descărcarea (eroare 403)

YouTube răspunde uneori cu `HTTP Error 403` și mesajul „Sign in to confirm
you're not a bot”. Nu e bug în program: YouTube blochează IP-urile de
server/datacenter și cere autentificare.

**Cum treci de blocaj — două variante care merg:**

1. **Rulează programul pe calculatorul tău.** Pe IP-ul de acasă, YouTube
   de obicei nu blochează deloc — comanda normală merge din prima.
2. **Dă-i cookies din browserul unde ești logat pe YouTube:**
   ```bash
   python3 clipper.py "https://www.youtube.com/watch?v=XXXX" --momente 4 --cookies-from-browser chrome
   ```
   Merge și cu `firefox` sau `edge`. Închide browserul înainte să rulezi,
   altfel yt-dlp nu poate citi cookies.

   Sau exportă cookies într-un fișier (cu extensia „Get cookies.txt” din
   Chrome) și folosește-l așa:
   ```bash
   python3 clipper.py "https://www.youtube.com/watch?v=XXXX" --momente 4 --cookies cookies.txt
   ```

## Ce NU face încă (de adăugat mai târziu)

- Nu postează singur pe TikTok — postarea rămâne manuală (TikTok Studio
  sau un programator), după ce aprobi clipul și captionul.
- Nu face voce AI — pentru narație se poate lega ElevenLabs mai târziu.
- Scorul e pe text, nu pe emoția din voce. Dacă un moment e tare prin ton,
  dar slab în cuvinte, nu-l va prinde. De asta verifici lista înainte de tăiere.

## Exemplu de rulare

Pe „Agrostrategia, TVR 1, 11.03.2024” (Mihaela Neagu, fabrica de zahăr),
programul a găsit singur, în top:

1. **09:27–09:55, scor 51** — 20.000 de tone de zahăr interzis, exact
   clipul 1. Hook: „acum au băgat 20.000 de tone aici”
2. **21:37–22:05, scor 43** — primul zahăr din cultura anului, preț 41€,
   fabricile din vest vând la 900€. Hook slab din cauza transcriptului
   garblat — verifică-l manual înainte să-l tai.
3. **23:12–23:40, scor 36** — contractul de 8.000 t cu retailerul, clipul 3.
   Hook: „un contract de 8.000 de tone pentru 2023”
4. **18:42–19:10, scor 31** — 50 de milioane de euro pentru fermieri.
   Hook: „sfecla de zahăr 50 de milioane de euro”

## Licență

MIT — vezi [LICENSE](LICENSE).
