"""Turn the script into an MP3: one TTS call per turn via OpenRouter, joined with ffmpeg."""
import os, subprocess, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
from common import or_post, TTS_MODELS, VOICES


def _tts(args):
    i, turn = args
    last = None
    for model in TTS_MODELS:
        try:
            audio = or_post("/audio/speech", {"model": model, "input": turn["text"], "voice": VOICES[turn["speaker"]],
                                              "response_format": "mp3"}, raw=True, timeout=120)
            if len(audio) > 1000:
                return i, audio
        except Exception as e:
            last = e
    raise RuntimeError(f"TTS failed for turn {i}: {last}")


def make_audio(turns, out_path):
    tmp = tempfile.mkdtemp(prefix="cw_")
    try:
        with ThreadPoolExecutor(3) as ex:
            res = dict(ex.map(_tts, enumerate(turns)))
        files = []
        for i in range(len(turns)):
            p = os.path.join(tmp, f"{i:03d}.mp3")
            open(p, "wb").write(res[i])
            files.append(p)
        lst = os.path.join(tmp, "list.txt")
        open(lst, "w").write("".join(f"file '{p}'\n" for p in files))
        # mono 64 kbps keeps a 10-minute episode around 5 MB; loudnorm gives podcast-standard levels
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,apad=pad_dur=0.4", "-ac", "1", "-ar", "44100", "-b:a", "64k", out_path],
                       check=True)
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                             "-of", "csv=p=0", out_path]).decode().strip())
        return dur
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
