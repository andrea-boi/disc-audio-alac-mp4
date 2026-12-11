#!/usr/bin/env python3
"""Extract Blu-ray playlist chapters to ALAC/M4A using bdinfo, FFmpeg and MP4Box.

Initial version: BDMV folder/disc root input. ISO support is not yet verified.
Chapter boundaries are read as integer 90 kHz ticks from `bdinfo --ffmpeg`.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from decimal import Decimal
from pathlib import Path


TICKS_PER_SECOND = Decimal(90000)


def run_capture(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command, check=True, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"Programma non trovato: {command[0]}") from exc
    except subprocess.CalledProcessError as exc:
        details = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(
            f"Comando fallito ({exc.returncode}): {' '.join(command)}\n{details}"
        ) from exc
    return result.stdout


def parse_tick_boundaries(text: str) -> list[tuple[int, int]]:
    values = re.findall(r"(?m)^\s*(START|END)=(\d+)\s*$", text)
    if not values:
        raise RuntimeError(
            "Non trovo coppie START/END nell'output di bdinfo. "
            "Controlla versione, playlist e percorso del disco."
        )

    intervals: list[tuple[int, int]] = []
    pending_start: int | None = None
    for label, raw_value in values:
        value = int(raw_value)
        if label == "START":
            if pending_start is not None:
                raise RuntimeError("Output bdinfo non valido: START consecutivi.")
            pending_start = value
        else:
            if pending_start is None:
                raise RuntimeError("Output bdinfo non valido: END senza START.")
            if value <= pending_start:
                raise RuntimeError("Intervallo capitolo non positivo.")
            intervals.append((pending_start, value))
            pending_start = None

    if pending_start is not None:
        raise RuntimeError("Output bdinfo incompleto: START senza END.")
    return intervals


def ffprobe_audio_streams(disc_root: Path, playlist: str) -> list[dict]:
    source = f"bluray:{disc_root}"
    output = run_capture([
        "ffprobe", "-v", "error", "-playlist", playlist,
        "-i", source, "-show_streams", "-of", "json"
    ])
    data = json.loads(output)
    return [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]


def format_seconds(ticks: int) -> str:
    # Decimal arithmetic avoids float rounding before passing times to FFmpeg.
    value = Decimal(ticks) / TICKS_PER_SECOND
    return format(value, ".9f")


def safe_filename(value: str) -> str:
    value = re.sub(r'[/:*?"<>|]+', "-", value).strip().rstrip(".")
    return value or "Track"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Estrae capitoli Blu-ray in ALAC e li rimuxa con MP4Box."
    )
    parser.add_argument("disc", help="Cartella radice del disco, contenente BDMV")
    parser.add_argument("-p", "--playlist", default="00001",
                        help="Playlist Blu-ray (default: 00001)")
    parser.add_argument("-o", "--output", default="Blu-ray ALAC",
                        help="Cartella di destinazione (default: ./Blu-ray ALAC)")
    parser.add_argument("--bdinfo", default=str(Path.home() / "bdinfo" / "bdinfo"),
                        help="Percorso dell'eseguibile bdinfo")
    parser.add_argument("--audio", type=int,
                        help="Indice della traccia audio nell'elenco mostrato (da 1)")
    parser.add_argument("--tracks", type=int,
                        help="Numero di tracce musicali da estrarre; se omesso viene chiesto")
    parser.add_argument("--titles",
                        help="Titoli separati da |, uno per traccia; se omesso usa Track 01, ecc.")
    parser.add_argument("--language", default="eng",
                        help="Tag lingua audio (default: eng)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Mostra i comandi senza estrarre")
    args = parser.parse_args()

    disc_root = Path(args.disc).expanduser().resolve()
    output_dir = Path(args.output).expanduser().resolve()
    bdinfo = str(Path(args.bdinfo).expanduser())

    if not disc_root.is_dir() or not (disc_root / "BDMV").is_dir():
        print("Errore: indicare la cartella del disco che contiene BDMV.", file=sys.stderr)
        return 2
    for program in (bdinfo, "ffprobe", "ffmpeg", "MP4Box"):
        if program == bdinfo:
            if not Path(program).is_file():
                print(f"Errore: bdinfo non trovato: {program}", file=sys.stderr)
                return 2
        elif shutil.which(program) is None:
            print(f"Errore: {program} non trovato nel PATH.", file=sys.stderr)
            return 2

    # bdinfo needs a destination argument for --ffmpeg; it prints commands and
    # chapter START/END values but does not perform the extraction in this mode.
    bdinfo_output = run_capture([
        bdinfo, "-p", args.playlist, "--ffmpeg",
        str(disc_root), str(output_dir / "bdinfo-placeholder")
    ])
    intervals = parse_tick_boundaries(bdinfo_output)
    if not intervals:
        raise RuntimeError("La playlist non contiene intervalli utilizzabili.")

    audio_streams = ffprobe_audio_streams(disc_root, args.playlist)
    if not audio_streams:
        raise RuntimeError("FFprobe non ha trovato tracce audio nella playlist.")

    print("\nTracce audio disponibili:")
    for index, stream in enumerate(audio_streams, start=1):
        stream_id = stream.get("id", "ID non disponibile")
        print(
            f"  {index}. ID={stream_id} | {stream.get('codec_name', '?')} | "
            f"{stream.get('sample_rate', '?')} Hz | "
            f"{stream.get('channels', '?')} canali | "
            f"{stream.get('channel_layout', '?')}"
        )

    selected = args.audio
    if selected is None:
        if len(audio_streams) == 1:
            selected = 1
            print("\nSelezionata automaticamente l'unica traccia audio.")
        else:
            selected = int(input("\nIndice della traccia audio da estrarre: ").strip())
    if not 1 <= selected <= len(audio_streams):
        raise RuntimeError("Indice audio fuori intervallo.")

    stream = audio_streams[selected - 1]
    stream_id = stream.get("id")
    if stream_id is None:
        raise RuntimeError(
            "FFprobe non ha fornito l'ID/PID della traccia audio; "
            "non posso costruire in sicurezza il mapping Blu-ray."
        )
    try:
        pid = int(str(stream_id), 0)
    except ValueError as exc:
        raise RuntimeError(f"ID audio non riconosciuto: {stream_id}") from exc
    map_spec = f"0:i:0x{pid:x}"

    print(f"\nIntervalli rilevati: {len(intervals)}")
    for i, (start, end) in enumerate(intervals, start=1):
        duration = Decimal(end - start) / TICKS_PER_SECOND
        print(
            f"  {i}. {format_seconds(start)} s -> {format_seconds(end)} s "
            f"(durata {duration:.9f} s)"
        )

    track_count = args.tracks
    if track_count is None:
        prompt = (
            f"\nQuanti intervalli sono tracce musicali? "
            f"(1-{len(intervals)}; non includere eventuale coda): "
        )
        track_count = int(input(prompt).strip())
    if not 1 <= track_count <= len(intervals):
        raise RuntimeError("Numero di tracce non valido.")

    if args.titles:
        titles = [item.strip() for item in args.titles.split("|")]
        if len(titles) != track_count or any(not item for item in titles):
            raise RuntimeError(
                "Fornire esattamente un titolo non vuoto per ogni traccia, separato da |."
            )
    else:
        titles = [f"Track {i:02d}" for i in range(1, track_count + 1)]

    print(
        "\nNota: i confini sono quelli della playlist Blu-ray, espressi in tick a "
        "90 kHz. Un file di riferimento può avere una durata leggermente diversa "
        "dal confine capitolo; verificare i risultati prima dell'uso definitivo."
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    for index, ((start, end), title) in enumerate(zip(intervals[:track_count], titles), start=1):
        filename = f"{index:02d} - {safe_filename(title)}.m4a"
        temporary = output_dir / f"{index:02d} - {safe_filename(title)}_TEMP.m4a"
        remux_mp4 = output_dir / f"{index:02d} - {safe_filename(title)}_REMUX.mp4"
        final_file = output_dir / filename

        if final_file.exists() or temporary.exists() or remux_mp4.exists():
            raise RuntimeError(
                f"File già esistente per la traccia {index}: "
                "non sovrascrivo. Scegli un'altra cartella o rimuovi i file."
            )

        start_seconds = format_seconds(start)
        duration_seconds = format_seconds(end - start)

        ffmpeg_command = [
            "ffmpeg", "-hide_banner", "-y",
            "-playlist", args.playlist,
            "-i", f"bluray:{disc_root}",
            "-ss", start_seconds,
            "-t", duration_seconds,
            "-map", map_spec,
            "-c:a", "alac",
            "-movflags", "use_metadata_tags",
            "-movie_timescale", "1000",
            "-write_btrt", "1",
            f"-metadata:s:a:0", f"language={args.language}",
            "-metadata", f"title={title}",
            "-metadata", f"track={index}/{track_count}",
            "-vn", "-sn", "-dn",
            str(temporary),
        ]
        mp4box_command = [
            "MP4Box", "-brand", "isom", "-rb", "M4A ",
            "-ab", "iso2", "-ab", "mp41",
            "-out", str(remux_mp4), str(temporary)
        ]

        print(f"\n[{index}/{track_count}] {title}")
        print("FFmpeg:", " ".join(ffmpeg_command))
        print("MP4Box:", " ".join(mp4box_command))
        if args.dry_run:
            continue

        run_capture(ffmpeg_command)
        run_capture(mp4box_command)
        remux_mp4.replace(final_file)
        temporary.unlink(missing_ok=True)
        print(f"Creato: {final_file}")

    if args.dry_run:
        print("\nDry-run completato: nessun file audio creato.")
    else:
        print("\nEstrazione completata. Verificare durate, tag e ascolto dei file.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, OSError, json.JSONDecodeError) as error:
        print(f"Errore: {error}", file=sys.stderr)
        raise SystemExit(1)
