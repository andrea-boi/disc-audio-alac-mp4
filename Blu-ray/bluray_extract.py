
#!/usr/bin/env python3
"""Extract Blu-ray playlist chapters to ALAC/M4A using bdinfo, FFmpeg and MP4Box.

Workflow:
1. Read playlist chapter boundaries from bdinfo (90 kHz ticks).
2. Encode the selected Blu-ray audio stream once to a complete ALAC file.
3. Split the ALAC file into individual tracks using stream copy.
4. Remux each track with MP4Box and save it as M4A.

Input: disc root folder containing BDMV.
ISO support is not yet verified.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
from decimal import Decimal, ROUND_DOWN
from pathlib import Path


TICKS_PER_SECOND = Decimal(90000)
MILLISECOND = Decimal("0.001")


def run_capture(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Programma non trovato: {command[0]}"
        ) from exc
    except subprocess.CalledProcessError as exc:
        details = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(
            f"Comando fallito ({exc.returncode}): "
            f"{shlex.join(command)}\n{details}"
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
                raise RuntimeError(
                    "Output bdinfo non valido: START consecutivi."
                )
            pending_start = value
        else:
            if pending_start is None:
                raise RuntimeError(
                    "Output bdinfo non valido: END senza START."
                )
            if value <= pending_start:
                raise RuntimeError("Intervallo capitolo non positivo.")

            intervals.append((pending_start, value))
            pending_start = None

    if pending_start is not None:
        raise RuntimeError(
            "Output bdinfo incompleto: START senza END."
        )

    return intervals


def ffprobe_audio_streams(
    disc_root: Path,
    playlist: str,
) -> list[dict]:
    source = f"bluray:{disc_root}"

    output = run_capture([
        "ffprobe",
        "-v", "error",
        "-playlist", playlist,
        "-i", source,
        "-show_streams",
        "-of", "json",
    ])

    data = json.loads(output)

    return [
        stream
        for stream in data.get("streams", [])
        if stream.get("codec_type") == "audio"
    ]


def format_seconds(ticks: int) -> str:
    value = Decimal(ticks) / TICKS_PER_SECOND
    return format(value, ".9f")


def format_milliseconds(value: Decimal) -> str:
    """Truncate a duration to milliseconds, without float conversion."""
    truncated = value.quantize(MILLISECOND, rounding=ROUND_DOWN)
    return format(truncated, ".3f")


def build_track_timings(
    intervals: list[tuple[int, int]],
    track_count: int,
) -> list[tuple[str, str]]:
    """Build cumulative split positions using truncated chapter durations."""
    timings: list[tuple[str, str]] = []
    current_start = Decimal("0")

    for start, end in intervals[:track_count]:
        duration_ticks = end - start
        duration = Decimal(duration_ticks) / TICKS_PER_SECOND

        start_text = format_milliseconds(current_start)
        duration_text = format_milliseconds(duration)

        timings.append((start_text, duration_text))

        # The next start follows the previous truncated duration.
        current_start += Decimal(duration_text)

    return timings


def build_ffmetadata(
    intervals: list[tuple[int, int]],
) -> str:
    lines = [";FFMETADATA1", ""]

    for start, end in intervals:
        lines.extend([
            "[CHAPTER]",
            "TIMEBASE=1/90000",
            f"START={start}",
            f"END={end}",
            "",
        ])

    return "\n".join(lines)


def safe_filename(value: str) -> str:
    value = re.sub(r'[/:*?"<>|]+', "-", value).strip().rstrip(".")
    return value or "Track"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Estrae i capitoli Blu-ray in ALAC: "
            "codifica unica della playlist e taglio in stream-copy."
        )
    )

    parser.add_argument(
        "disc",
        help="Cartella radice del disco, contenente BDMV",
    )
    parser.add_argument(
        "-p", "--playlist",
        default="00001",
        help="Playlist Blu-ray (default: 00001)",
    )
    parser.add_argument(
        "-o", "--output",
        default="Blu-ray ALAC",
        help="Cartella di destinazione (default: ./Blu-ray ALAC)",
    )
    parser.add_argument(
        "--bdinfo",
        default=str(Path.home() / "bdinfo" / "bdinfo"),
        help="Percorso dell'eseguibile bdinfo",
    )
    parser.add_argument(
        "--audio",
        type=int,
        help="Indice della traccia audio nell'elenco mostrato (da 1)",
    )
    parser.add_argument(
        "--tracks",
        type=int,
        help="Numero di tracce musicali da estrarre",
    )
    parser.add_argument(
        "--titles",
        help="Titoli separati da |, uno per traccia",
    )
    parser.add_argument(
        "--language",
        default="eng",
        help="Tag lingua audio (default: eng)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Mostra i comandi senza estrarre",
    )

    args = parser.parse_args()

    disc_root = Path(args.disc).expanduser().resolve()
    output_dir = Path(args.output).expanduser().resolve()
    bdinfo = str(Path(args.bdinfo).expanduser())

    if not disc_root.is_dir() or not (disc_root / "BDMV").is_dir():
        print(
            "Errore: indicare la cartella del disco che contiene BDMV.",
            file=sys.stderr,
        )
        return 2

    for program in (bdinfo, "ffprobe", "ffmpeg", "MP4Box"):
        if program == bdinfo:
            if not Path(program).is_file():
                print(
                    f"Errore: bdinfo non trovato: {program}",
                    file=sys.stderr,
                )
                return 2
        elif shutil.which(program) is None:
            print(
                f"Errore: {program} non trovato nel PATH.",
                file=sys.stderr,
            )
            return 2

    # bdinfo prints the chapter boundaries in integer 90 kHz ticks.
    bdinfo_output = run_capture([
        bdinfo,
        "-p", args.playlist,
        "--ffmpeg",
        str(disc_root),
        str(output_dir / "bdinfo-placeholder"),
    ])

    intervals = parse_tick_boundaries(bdinfo_output)

    if not intervals:
        raise RuntimeError(
            "La playlist non contiene intervalli utilizzabili."
        )

    audio_streams = ffprobe_audio_streams(
        disc_root,
        args.playlist,
    )

    if not audio_streams:
        raise RuntimeError(
            "FFprobe non ha trovato tracce audio nella playlist."
        )

    print("\nTracce audio disponibili:")

    for index, stream in enumerate(audio_streams, start=1):
        stream_id = stream.get("id", "ID non disponibile")

        print(
            f"  {index}. ID={stream_id} | "
            f"{stream.get('codec_name', '?')} | "
            f"{stream.get('sample_rate', '?')} Hz | "
            f"{stream.get('channels', '?')} canali | "
            f"{stream.get('channel_layout', '?')}"
        )

    selected = args.audio

    if selected is None:
        if len(audio_streams) == 1:
            selected = 1
            print(
                "\nSelezionata automaticamente "
                "l'unica traccia audio."
            )
        else:
            selected = int(
                input(
                    "\nIndice della traccia audio da estrarre: "
                ).strip()
            )

    if not 1 <= selected <= len(audio_streams):
        raise RuntimeError("Indice audio fuori intervallo.")

    stream = audio_streams[selected - 1]
    stream_id = stream.get("id")

    if stream_id is None:
        raise RuntimeError(
            "FFprobe non ha fornito l'ID/PID della traccia audio."
        )

    try:
        pid = int(str(stream_id), 0)
    except ValueError as exc:
        raise RuntimeError(
            f"ID audio non riconosciuto: {stream_id}"
        ) from exc

    map_spec = f"0:i:0x{pid:x}"

    print(f"\nIntervalli rilevati: {len(intervals)}")

    for index, (start, end) in enumerate(intervals, start=1):
        duration = Decimal(end - start) / TICKS_PER_SECOND

        print(
            f"  {index}. {format_seconds(start)} s -> "
            f"{format_seconds(end)} s "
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
        titles = [
            item.strip()
            for item in args.titles.split("|")
        ]

        if (
            len(titles) != track_count
            or any(not item for item in titles)
        ):
            raise RuntimeError(
                "Fornire esattamente un titolo non vuoto "
                "per ogni traccia, separato da |."
            )
    else:
        titles = [
            f"Track {index:02d}"
            for index in range(1, track_count + 1)
        ]

    timings = build_track_timings(intervals, track_count)

    print(
        "\nProcedura: codifica ALAC unica della playlist, "
        "seguita dal taglio dei brani in stream-copy."
    )
    print(
        "I tempi di separazione sono troncati al millisecondo "
        "e cumulativi, come nel metodo verificato."
    )

    for index, (start, duration) in enumerate(timings, start=1):
        print(
            f"  Traccia {index}: inizio {start} s, "
            f"durata {duration} s"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    work_dir = output_dir / ".bluray_extract_work"

    if work_dir.exists():
        raise RuntimeError(
            f"La cartella di lavoro esiste già: {work_dir}\n"
            "Controllala ed eventualmente rimuovila prima di riprovare."
        )

    track_files = []

    for index, title in enumerate(titles, start=1):
        filename = (
            f"{index:02d} - {safe_filename(title)}.m4a"
        )
        final_file = output_dir / filename

        if final_file.exists():
            raise RuntimeError(
                f"File già esistente: {final_file}\n"
                "Non sovrascrivo i file."
            )

        track_files.append(final_file)

    metadata_file = work_dir / "chapters.ffmeta"
    full_playlist = work_dir / "full_playlist.m4a"

    ffmetadata_text = build_ffmetadata(intervals)

    full_encode_command = [
        "ffmpeg",
        "-hide_banner", "-y",
        "-playlist", args.playlist,
        "-i", f"bluray:{disc_root}",
        "-f", "ffmetadata",
        "-i", str(metadata_file),
        "-map", map_spec,
        "-c:a", "alac",
        "-sample_fmt", "s32p",
        "-metadata:s:a:0", f"language={args.language}",
        "-map_chapters", "1",
        "-vn", "-sn", "-dn",
        str(full_playlist),
    ]

    split_commands = []

    for index, (title, timing, final_file) in enumerate(
        zip(titles, timings, track_files),
        start=1,
    ):
        start_seconds, duration_seconds = timing

        temporary = work_dir / f"{index:02d}_TEMP.mp4"
        remux_mp4 = work_dir / f"{index:02d}_REMUX.mp4"

        ffmpeg_split_command = [
            "ffmpeg",
            "-hide_banner", "-y",
            "-ss", start_seconds,
            "-i", str(full_playlist),
            "-t", duration_seconds,
            "-map", "0:a:0",
            "-c:a", "copy",
            "-map_metadata", "0",
            "-metadata", f"title={title}",
            "-metadata", f"track={index}/{track_count}",
            "-brand", "isom",
            "-vn", "-sn", "-dn",
            str(temporary),
        ]

        mp4box_command = [
            "MP4Box",
            "-brand", "isom",
            "-rb", "M4A ",
            "-ab", "iso2",
            "-ab", "mp41",
            "-out", str(remux_mp4),
            str(temporary),
        ]

        split_commands.append((
            title,
            ffmpeg_split_command,
            mp4box_command,
            remux_mp4,
            temporary,
            final_file,
        ))

    print("\nFFmpeg - codifica completa della playlist:")
    print(shlex.join(full_encode_command))

    print("\nFFmetadata - capitoli:")
    print(ffmetadata_text)

    for (
        title,
        ffmpeg_command,
        mp4box_command,
        remux_mp4,
        temporary,
        final_file,
    ) in split_commands:
        print(f"\nTraccia: {title}")
        print("FFmpeg stream-copy:", shlex.join(ffmpeg_command))
        print("MP4Box:", shlex.join(mp4box_command))
        print(f"Output finale: {final_file}")

    if args.dry_run:
        print(
            "\nDry-run completato: nessun file audio creato."
        )
        return 0

    work_dir.mkdir(parents=True)

    try:
        metadata_file.write_text(
            ffmetadata_text,
            encoding="utf-8",
        )

        print("\nCodifica ALAC dell'intera playlist...")
        run_capture(full_encode_command)

        for (
            title,
            ffmpeg_command,
            mp4box_command,
            remux_mp4,
            temporary,
            final_file,
        ) in split_commands:
            print(f"\nEstrazione in stream-copy: {title}")

            run_capture(ffmpeg_command)
            run_capture(mp4box_command)

            remux_mp4.replace(final_file)
            temporary.unlink(missing_ok=True)

            print(f"Creato: {final_file}")

    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    print(
        "\nEstrazione completata. "
        "Verificare durate, tag e ascolto dei file."
    )

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (
        RuntimeError,
        ValueError,
        OSError,
        json.JSONDecodeError,
    ) as error:
        print(f"Errore: {error}", file=sys.stderr)
        raise SystemExit(1)
