# Blu-ray Audio Extraction to ALAC Tracks in MP4 Containers
Extract Blu-ray audio into ALAC tracks in MP4 containers with bit-perfect quality. 

This guide explains how to extract audio from a Blu-ray Disc containing a complete album or live recording, split it into individual tracks, encode them in Apple Lossless (ALAC), and remux the resulting files into standard MP4 containers.

The source can be either a Blu-ray ISO image or a Blu-ray folder structure (BDMV).

## 1. Required tools

You will need:

- **FFmpeg** – to extract, split and encode the audio.
- **GPAC / MP4Box** – to remux the resulting files and set the MP4 brands.
- **A Blu-ray analysis tool** – to inspect the disc structure and identify the correct playlist and timing information.

Install FFmpeg and GPAC with Homebrew:

```bash
brew install ffmpeg
brew install gpac
```

Check that both tools are available:

```bash
ffmpeg -version
MP4Box -version
```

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

These tools help identify playlists, clips and disc structure. They are analysis tools, not audio extractors.

## 2. Identify the correct playlist and exact timecodes

Analyse the Blu-ray before extracting the audio. Identify the correct playlist and the audio stream you intend to use.

For an album containing multiple tracks, determine the exact start and end timecodes of every track.

Do not estimate boundaries by listening or round the values. Small timing errors can cause missing audio, duplicated passages, silence or incorrect transitions.

For every track, record:

- Track number.
- Actual track title.
- Exact start timecode.
- Exact end timecode.
- Exact duration.

Make sure the timecodes refer to the correct playlist and audio programme. A Blu-ray may contain several playlists, different versions, bonus material or alternative audio streams.

BDInfo-style reports help identify the disc structure, but the musical track boundaries may still need to be determined from playlist, chapter or other reliable disc information.

**Important:** Exact timecodes do not automatically guarantee frame-accurate cuts when using stream copy. Compressed audio is stored in packets, and packet boundaries can constrain cuts. For accurate boundaries, verify the resulting durations and listen to the beginning and end of each track. When necessary, decode and re-encode the audio to ALAC rather than relying on packet-level stream copying.

## 3. Extract the Blu-ray audio

Inspect the available streams:

```bash
ffmpeg -i "/path/to/source.iso"
```

For a BDMV source, for example:

```bash
ffmpeg -i "/path/to/BDMV/STREAM/00001.m2ts"
```

Identify the correct audio stream. Do not assume that the desired audio is always `0:a:0`.

To extract and encode the selected stream to ALAC:

```bash
ffmpeg -i "/path/to/source.iso" \
-map 0:a:0 \
-c:a alac \
-vn \
"Full_Album.mp4"
```

Replace the source path and stream selection with the values appropriate to the disc.

The output is deliberately saved with an `.mp4` extension.

### Audio Format Preservation – ALAC Only

All resulting audio tracks must remain in **Apple Lossless (ALAC)** throughout the entire workflow.

Do not convert the extracted or processed tracks into other audio formats, including FLAC, WAV, AIFF or lossy formats such as MP3 or AAC.

**No additional audio conversion or re-encoding must be performed at any stage, including after the final MP4Box remuxing.** The final files must retain their ALAC audio streams exactly as created during the extraction and splitting process.

The final change from `.mp4` to `.m4a` must be a filename extension change only. It must not involve audio conversion, re-encoding or any modification of the audio stream.

The purpose of this workflow is to preserve the original audio content in ALAC while changing only the container branding and filename extension as specified. Any subsequent conversion or re-encoding would defeat this purpose.

When the original Blu-ray audio uses a different codec, it must be decoded and encoded to ALAC as the initial lossless conversion. This preserves the decoded PCM audio samples exactly, maintaining the original Blu-ray sound quality and ensuring that each track is split according to the exact supplied timecodes, without any loss or alteration of audio content.

## 4. Split the album into individual tracks

Use the exact start timecodes and durations identified during Blu-ray analysis.

The following is an illustrative example. Replace the values and track titles with the actual information for the album.

```bash
ffmpeg -i "Full_Album.mp4" \
-ss 00:00:00.000 \
-t 00:07:22.316 \
-map 0:a:0 \
-c:a alac \
"01 - [Track Title].mp4"
```

For each subsequent track, change:

- `-ss` to the exact start time.
- `-t` to the exact duration.
- The output filename to the track number and actual title.

Example:

```bash
ffmpeg -i "Full_Album.mp4" \
-ss [START_TIME] \
-t [DURATION] \
-map 0:a:0 \
-c:a alac \
"02 - [Actual Track Title].mp4"
```

Repeat for every track.

The examples re-encode the audio to ALAC, allowing the requested cut positions to be handled more accurately than packet-level stream copying.

After splitting, check the durations and listen to the beginning and end of every track. Confirm that transitions are correct and no audio is missing or duplicated.

## 5. Remux each track with MP4Box

After creating the ALAC files, remux each one with MP4Box.

Use:

```bash
MP4Box -brand isom -ab iso2 -ab mp41 \
-out "01 - [Track Title]_remuxed.mp4" \
"01 - [Track Title].mp4"
```

Repeat for all tracks, changing the filenames accordingly.

The required brand settings are:

- `-brand isom`
- `-ab iso2`
- `-ab mp41`

**Do not use `-rb "M4A "`.**

Keep the output files as `.mp4` at this stage.

## 6. Rename the files from .mp4 to .m4a

After MP4Box has finished remuxing, manually change each output filename extension from `.mp4` to `.m4a`.

For example:

```text
01 - [Track Title]_remuxed.mp4
```

becomes:

```text
01 - [Track Title]_remuxed.m4a
```

This changes the filename extension, not the audio data or MP4 container structure.

**The correct order is essential:**

1. Create the ALAC files with the `.mp4` extension.
2. Remux them with MP4Box using the specified brands.
3. Manually rename the resulting files from `.mp4` to `.m4a`.

Do not rename the files before running MP4Box.

**7. Final Verification**
Check all resulting files to ensure that:
* All tracks are present, corresponding to the original Blu-ray track listing or chapter structure.
* The audio codec is ALAC (Apple Lossless).
* The original sample rate and bit depth are preserved.
* All track durations match the supplied timecodes.
* Playback is correctly recognised as MP4 container with ALAC audio.
* The MP4 container has the following exact brand configuration:
    * major_brand: isom
    * compatible_brands: isomiso2mp41
You can verify the major brand and compatible brands using LosslessCut by opening the file and inspecting or editing its Metadata.

## Summary

1. Analyse the Blu-ray ISO or BDMV folder.
2. Identify the correct playlist and audio stream.
3. Determine the exact timecodes for every track.
4. Extract and encode the audio to ALAC.
5. Split the album into individual `.mp4` files.
6. Remux each file with MP4Box using `-brand isom -ab iso2 -ab mp41`.
7. Manually rename the resulting files from `.mp4` to `.m4a`.
8. Verify the final audio files.

**The most critical requirements are accurate Blu-ray timecodes and the correct order of extraction, remuxing and renaming.**
