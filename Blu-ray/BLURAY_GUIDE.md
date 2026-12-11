# Blu-ray Audio Extraction to ALAC Tracks in MP4 Containers

This guide explains how to extract audio from a Blu-ray Disc containing a complete album or live recording, create individual Apple Lossless (ALAC) tracks directly from the selected Blu-ray source, and remux the resulting files into standard MP4 containers.

The source can be either a Blu-ray ISO image or a Blu-ray folder structure (BDMV). The workflow uses the correct playlist and audio stream as the source for every track.

## 1. Required tools

The guide provides two alternative workflows: **Option A**, a manual Terminal workflow using FFmpeg and MP4Box commands, and **Option B**, an optional Python script that automates playlist interval detection, ALAC extraction and MP4Box remuxing. Choose one workflow; the manual procedure remains available independently of the script.

You will need:

- **FFmpeg built with `libbluray` support** – to open Blu-ray playlists, read the selected audio stream, split and encode the audio.
- **GPAC / MP4Box** – to remux the resulting files and set the MP4 brands.
- **A Blu-ray analysis tool** – to inspect the disc structure and identify the correct playlist, audio stream and timing information. For Option B, the script specifically uses the `bdinfo` command-line tool from [schnusch/bdinfo](https://github.com/schnusch/bdinfo).
- **Python 3** – required only for Option B.

### Install Homebrew (if it is not already installed)

Homebrew is the package manager used in the commands below. If it is not installed on your Mac, install it using the official installer:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

At the end of the installation, follow the **Next steps** displayed by the installer to add Homebrew to your shell's `PATH`. The required command differs between Apple Silicon and Intel Macs. Then open a new Terminal window (or apply the commands shown by the installer) and verify the installation:

```bash
brew --version
```

### Install FFmpeg with Blu-ray support on macOS

The standard Homebrew Core formula for `ffmpeg` does not currently enable `libbluray`. Installing `libbluray` separately alongside that formula is not sufficient: FFmpeg itself must be built with the library enabled.

Use the third-party `homebrew-ffmpeg` tap, which provides an option to compile FFmpeg with `libbluray`:

```bash
brew tap homebrew-ffmpeg/ffmpeg
brew install homebrew-ffmpeg/ffmpeg/ffmpeg --with-libbluray
brew install gpac
```

If you already installed FFmpeg from Homebrew Core, uninstall that formula before installing the tap version:

```bash
brew uninstall ffmpeg
```

The tap formula installs `libbluray` as a dependency when the option is enabled and configures FFmpeg to use it. You do not need to install `libbluray` separately.

Verify that the installed FFmpeg exposes the Blu-ray protocol:

```bash
ffmpeg -protocols | grep -i bluray
```

The output must include `bluray`. You can also inspect the protocol options with:

```bash
ffmpeg -h protocol=bluray
```

If the protocol is not listed, do not continue with a `bluray:` input. Check that the tap version of FFmpeg is the one being run:

```bash
which ffmpeg
ffmpeg -buildconf
```

### Optional: AACS keys for encrypted Blu-ray discs

Some commercial Blu-ray discs are protected with AACS encryption. To access AACS-protected content, the system also needs the `libaacs` library and a compatible key database. This is separate from `libbluray`: installing `libbluray` or enabling FFmpeg's `bluray:` protocol does not, by itself, provide AACS decryption.

Install the library with Homebrew:

```bash
brew install libaacs
```

The [FindVUK Online Database](https://fvonline-db.bplaced.net/) provides a community-maintained `KEYDB.cfg` database. Download the database from the FindVUK website and extract the downloaded archive if necessary.

On macOS, the location specified by FindVUK for the AACS key database is:

```text
~/Library/Preferences/aacs/keydb.cfg
```

Create the directory if it does not already exist:

```bash
mkdir -p ~/Library/Preferences/aacs
```

Then copy the downloaded database file into that directory, using the filename `keydb.cfg` (lowercase). For example, if the file is in your Downloads folder:

```bash
cp ~/Downloads/KEYDB.cfg ~/Library/Preferences/aacs/keydb.cfg
```

Adjust the source path if the downloaded file is in a different location.

The database is intended for standard Blu-ray discs using AACS 1.0, including Pure Audio Blu-ray discs and Blu-ray movies with high-resolution audio. It does **not** support UHD 4K Blu-ray discs protected with AACS 2.0.

The database may not contain keys for every standard Blu-ray disc, and availability can vary. This step does not guarantee that every protected disc can be read. AACS support also depends on the installed libraries and the disc.

Use these components only with discs and content you are legally entitled to access, and comply with the laws applicable in your country.

### Blu-ray analysis tools

The original [BDInfo](https://github.com/UniqProject/BDInfo) is widely used to inspect Blu-ray discs.

For macOS, alternatives include:

**bdinfo-rs** – a native Rust reimplementation with a graphical interface and command-line version. It supports macOS, BDMV folders and ISO images.

```bash
brew install --cask agentjp/tap/bdinfo-rs-gui
```

Project: https://github.com/agentjp/bdinfo-rs

**BDInfoCLI** – a command-line version with macOS builds for Intel and Apple Silicon.

Project: https://github.com/tetrahydroc/BDInfoCLI

These tools help identify playlists, clips and disc structure. They are analysis tools, not audio extractors. The Python script described in Option B requires the separate `schnusch/bdinfo` command-line program; the GUI and other BDInfo implementations are not interchangeable with that dependency.

For technical background on GPAC and its filter architecture, see the project publications: [GPAC](https://doi.org/10.1145/1291233.1291452) and [GPAC Filters](https://doi.org/10.1145/3339825.3394929).

## 2. Identify the correct playlist and exact timecodes

Analyse the Blu-ray before extracting the audio. Identify the correct playlist and the audio stream you intend to use.

For an album containing multiple tracks, determine the exact start and end timecodes of every track, measured from the beginning of the selected playlist/programme.

For every track, record:

- Track number.
- Actual track title.
- Exact start timecode.
- Exact end timecode.
- Exact duration.

Make sure the timecodes refer to the correct playlist and audio programme. A Blu-ray may contain several playlists, different versions, bonus material or alternative audio streams.

BDInfo-style reports help identify the disc structure, but the musical track boundaries may still need to be determined from playlist, chapter or other reliable disc information.

**Important:** The input used by FFmpeg must represent the complete selected playlist in the correct playback order. With FFmpeg compiled with `libbluray`, you can open a mounted Blu-ray disc or BDMV folder through the `bluray:` protocol and specify the playlist number. For example:

```bash
ffmpeg -playlist 00001 -i "bluray:/path/to/mounted_disc" -map 0:a:0 -f null -
```

Replace `00001` with the actual playlist number (the numeric part of the `.mpls` filename) and use the path to the mounted disc root, which contains the `BDMV` folder. For an ISO image, mount it in macOS first and use its mounted volume path. Confirm that FFmpeg opens the intended playlist and identifies the expected audio stream before using it for extraction.

A playlist may reference multiple M2TS clips. The `bluray:` input lets FFmpeg read the playlist as a continuous programme; do not use one individual M2TS clip as the source for the whole album unless you have confirmed that it contains the complete programme.

Exact timecodes do not by themselves guarantee sample-exact cuts. Verify the resulting durations and listen to the beginning and end of every track, especially at transitions.

## Option A – Manual workflow

The following sections describe the manual procedure. They remain usable without Python or the `bdinfo` command-line tool.

## 3. Create each ALAC track directly from the Blu-ray source

**Do not create a full-album ALAC file as an intermediate step.** Each individual track must be read from the original selected Blu-ray source and encoded to ALAC once.

First, inspect the selected playlist and identify the correct audio stream. For a mounted Blu-ray disc or BDMV folder, use the `bluray:` protocol and the playlist number:

```bash
ffmpeg -playlist 00001 -i "bluray:/path/to/mounted_disc"
```

Replace the example playlist number and path with the actual values. Confirm that FFmpeg lists the expected audio streams. Do not assume that `0:a:0` is the desired stream; select the stream identified during disc analysis.

Use the following command as a template for each track:

```bash
ffmpeg -playlist 00001 -i "bluray:/path/to/selected_disc" \
-ss 00:00:00.000 \
-t 00:07:22.316 \
-map 0:a:0 \
-c:a alac \
-movflags use_metadata_tags \
-movie_timescale 1000 \
-write_btrt 1 \
-vn \
"01 - [Actual Track Title].mp4"
```

The three muxing options shown above are part of the validated FFmpeg command configuration for this workflow. Keep them together; they were tested as a set, so this guide does not claim that any one of them alone causes the matching result.

Replace the example values with the actual information:

- Input path: the source that represents the complete, correct playlist/programme.
- `-ss`: the exact track start time, relative to the beginning of that playlist/programme.
- `-t`: the exact track duration.
- `-map`: the selected audio stream. Do not assume `0:a:0` is correct; use the stream identified during inspection.
- Output filename: the track number and actual title.
- `-movflags use_metadata_tags`: write metadata using the `mdta` metadata scheme.
- `-movie_timescale 1000`: set the MP4 movie-header timescale to 1000.
- `-write_btrt 1`: write the bitrate box (`btrt`) in the output.

In this command, `-ss` is placed after `-i` so FFmpeg decodes from the input and applies the requested start position during processing. This avoids relying on packet-level stream-copy cuts. It does not remove the need to verify the actual boundaries and resulting files.

Repeat the command for every track, changing only the start time, duration and output filename as required. Each command must read from the original selected Blu-ray source—not from another ALAC track or an intermediate full-album file.

### Audio format preservation – ALAC only

All resulting audio tracks must be encoded in **Apple Lossless (ALAC)**.

DVD and Blu-ray audio is stored in its original disc codec, not ALAC, so it must be decoded and encoded into ALAC. ALAC preserves the decoded PCM audio samples without loss during this conversion.

Do not create intermediate FLAC, WAV, AIFF, MP3 or AAC files. Do not encode a full album to ALAC and then encode the individual tracks from that ALAC file again.

**Once an individual ALAC track has been created, do not convert or re-encode its audio again.** MP4Box must only remux the existing ALAC stream into the required MP4 container.

The output files must retain the `.mp4` extension until MP4Box remuxing is complete. The later change from `.mp4` to `.m4a` is a manual filename extension change only.

## 4. Verify the individual ALAC tracks

After creating all tracks, check that:

- Every expected track has been created.
- The audio codec is ALAC.
- The track durations correspond to the supplied timecodes.
- The beginnings, endings and transitions are correct.
- No audio is missing or duplicated.

Listen to the beginning and end of every track. If a boundary is incorrect, correct the timecode and recreate that track directly from the original Blu-ray source. Do not repair it by re-encoding an already-created ALAC track.

## 5. Remux each track with MP4Box

After creating and checking the ALAC files, remux each one with MP4Box. This operation changes the container configuration; it must not re-encode the audio.

Use:

```bash
MP4Box -brand isom -rb "M4A " -ab iso2 -ab mp41 \
-out "01 - [Actual Track Title]_remuxed.mp4" \
"01 - [Actual Track Title].mp4"
```

Repeat for all tracks, changing the filenames accordingly.

The required brand settings are:

- `-brand isom`
- `-ab iso2`
- `-ab mp41`

Use `-rb "M4A "` as shown in the validated command. It removes the `M4A ` brand while retaining the explicitly specified `isom`, `iso2` and `mp41` brands.

Keep the output files as `.mp4` at this stage. Do not perform any audio conversion or re-encoding during or after remuxing.

## 6. Rename the files from .mp4 to .m4a

After MP4Box has finished remuxing, manually change each output filename extension from `.mp4` to `.m4a`.

For example:

```text
01 - [Actual Track Title]_remuxed.mp4
```

becomes:

```text
01 - [Actual Track Title]_remuxed.m4a
```

This changes the filename extension, not the audio data or MP4 container structure.

**The correct order is essential:**

1. Create each individual ALAC track directly from the original selected Blu-ray source.
2. Remux each ALAC track with MP4Box using the specified brands.
3. Manually rename the resulting files from `.mp4` to `.m4a`.

Do not rename the files before running MP4Box.

## 7. Final verification

Check all resulting files to ensure that:

- All tracks are present and correspond to the intended track listing.
- The audio codec is ALAC (Apple Lossless).
- The sample rate and audio properties are as expected for the decoded source.
- All track durations match the supplied timecodes.
- Playback is correctly recognised as an MP4 container with ALAC audio.
- The MP4 container has the following exact brand configuration:
  - `major_brand: isom`
  - `compatible_brands: isomiso2mp41`

You can verify the major brand and compatible brands using **LosslessCut** by opening the file and inspecting its Metadata.

## 9. LosslessCut – trimming audio without re-encoding

If you need to remove a few seconds from the beginning or end of a track, you can use **LosslessCut**:

https://github.com/mifi/lossless-cut

LosslessCut allows you to trim media without re-encoding the audio, preserving the existing ALAC audio stream.

**Important:** Use LosslessCut in lossless mode and make sure that audio streams are not re-encoded. Since lossless cutting operates on packet boundaries, the actual cut position may be constrained by the audio packet structure. Always verify the resulting duration and playback after trimming.

## Option B – Automated workflow with Python

This optional workflow uses the separate script [`bluray_extract.py`](bluray_extract.py) to read playlist intervals, identify the audio stream, create individual ALAC files with FFmpeg and remux them with MP4Box.

### Current testing status and limitations

**Tested so far:** the script has been run in `--dry-run` mode with a Blu-ray disc-root folder containing a `BDMV` directory. In that test it detected the playlist intervals and audio stream and printed the corresponding FFmpeg and MP4Box commands.

**Not yet verified:** a complete automated extraction/remux run, ISO input, and other Blu-ray input layouts. The script currently accepts a disc-root folder containing `BDMV`; it does not accept an ISO image directly. Do not treat ISO support as available.

### Requirements

- Python 3.
- FFmpeg with `libbluray` support, including `ffprobe`.
- GPAC / MP4Box.
- The `schnusch/bdinfo` command-line executable: https://github.com/schnusch/bdinfo

The script's default location for `bdinfo` is `~/bdinfo/bdinfo`. If it is installed elsewhere, pass its path with `--bdinfo`.

### Run the script

Download `bluray_extract.py` from the repository and run it from Terminal. The first argument is the Blu-ray disc-root folder, which must contain `BDMV`.

```bash
python3 /path/to/bluray_extract.py "/path/to/disc_root" --dry-run
```

The dry run analyses the selected playlist, lists the audio streams and detected intervals, asks how many intervals are actual music tracks, and prints the commands without extracting audio. Review the list carefully: some playlists may include a short trailing interval that is not a musical track. Do not include such a tail in the track count.

When the dry run is correct, run the script without `--dry-run`:

```bash
python3 /path/to/bluray_extract.py "/path/to/disc_root"
```

By default, the script uses playlist `00001`, writes to `./Blu-ray ALAC`, and looks for `bdinfo` at `~/bdinfo/bdinfo`. These can be changed with `--playlist`, `--output` and `--bdinfo`. Use `--help` to see all available options.

You can also provide the number of musical tracks and titles explicitly:

```bash
python3 /path/to/bluray_extract.py "/path/to/disc_root" \
  --playlist 00001 \
  --output "/path/to/output" \
  --tracks 5 \
  --titles "Track One|Track Two|Track Three|Track Four|Track Five"
```

The script reads chapter boundaries as integer 90 kHz ticks and converts them to decimal seconds for FFmpeg. It detects the selected audio stream's PID and maps that stream explicitly. It does not force a sample rate or channel count: FFmpeg encodes the selected source stream to ALAC using its decoded audio properties.

For each track, the script applies the FFmpeg options `-movflags use_metadata_tags`, `-movie_timescale 1000` and `-write_btrt 1`, then uses MP4Box with `-brand isom -rb "M4A " -ab iso2 -ab mp41` to remux the ALAC file. It does not create an intermediate full-album ALAC file.

The script refuses to overwrite existing output files. Review the detected track count and titles before allowing extraction to proceed.

**Important:** the 90 kHz playlist timebase does not, by itself, guarantee sample-exact boundaries at every audio sample rate. Verify the resulting durations and listen to the beginning and end of each track. A reference file may use a slightly different endpoint from a Blu-ray chapter boundary.

## 10. AI Instructions

Use ChatGPT or another AI assistant to generate the complete processing commands directly in the conversation.

For **Option A**, provide the AI with:

- The URL of this GitHub repository.
- The local path to the Blu-ray source.
- The selected playlist and the input method that exposes the complete playlist as one continuous programme.
- The selected audio stream information.
- The output folder.
- The actual track titles.
- The exact start timecodes and durations for every track.

Ask the AI to generate one complete, ready-to-run sequence of Terminal commands containing all necessary FFmpeg and MP4Box operations. The AI must not silently guess the playlist, stream mapping, source path or track timings; it must ask for clarification if any of these are missing or ambiguous.

For **Option B**, ask the AI for help configuring or running the repository's `bluray_extract.py` script. Do not ask it to invent a replacement script or silently change the tested workflow.

For either option, the AI must preserve the central requirements:

- Create every individual track directly from the original selected Blu-ray source.
- Encode each track to ALAC only once.
- Never create an intermediate full-album ALAC file for subsequent splitting.
- Apply the validated FFmpeg muxer options together: `-movflags use_metadata_tags`, `-movie_timescale 1000` and `-write_btrt 1`.
- Apply the MP4Box options: `-brand isom -rb "M4A " -ab iso2 -ab mp41`.
- Use MP4Box only to remux the already-created ALAC tracks, without audio re-encoding.
- Verify the resulting files, durations, tags and playback.

**Important:** the final `.mp4` to `.m4a` extension change is a filename change only. No further audio conversion or remuxing is required.

## Summary

1. Analyse the Blu-ray source and identify the correct playlist, complete programme input and audio stream.
2. Determine the exact timecodes and durations for every track.
3. Choose one of the two workflows: Option A (manual FFmpeg and MP4Box commands) or Option B (the separate Python script, currently tested in dry-run mode with a BDMV folder).
4. Create each individual ALAC track directly from the original selected Blu-ray source, encoding it once.
5. Verify the tracks.
6. Remux each track with MP4Box using `-brand isom -rb "M4A " -ab iso2 -ab mp41`.
7. Rename the resulting files from `.mp4` to `.m4a` where required.
8. Verify the final audio files.

**The most critical requirements are using the complete correct playlist, applying accurate track timecodes, encoding each track to ALAC only once, and never re-encoding after the ALAC tracks have been created.**
