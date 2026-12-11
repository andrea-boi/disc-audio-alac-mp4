# DVD Audio Extraction to ALAC in MP4

This guide explains how to extract audio from a DVD containing a complete album, concert or live recording, split it into individual tracks, encode them in Apple Lossless (ALAC), and remux the resulting files into standard MP4 containers.

The objective is to preserve the original audio content and quality while creating separate ALAC files for each track, using the exact supplied timecodes.

## 1. Requirements

The following tools are used on macOS:

- **FFmpeg** – audio extraction, splitting and ALAC encoding.
- **MP4Box (GPAC)** – remuxing audio files into MP4 containers.
- **MakeMKV** – identifying and extracting the correct DVD title when necessary.
- **MediaInfo** – inspecting audio streams, codecs, sample rates and bit depths.
- **libdvdcss (optional)** – CSS decryption support for compatible software that uses the libdvdread/libdvdcss libraries.

### Install Homebrew (if it is not already installed)

Homebrew is the package manager used in the commands below. If it is not installed on your Mac, install it using the official installer:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

At the end of the installation, follow the **Next steps** displayed by the installer to add Homebrew to your shell's `PATH`. The required command differs between Apple Silicon and Intel Macs. Then open a new Terminal window (or apply the commands shown by the installer) and verify the installation:

```bash
brew --version
```

Install FFmpeg, GPAC and (if needed) libdvdcss using Homebrew:

```bash
brew install ffmpeg
brew install gpac
brew install libdvdcss
```

Check that the main tools are available:

```bash
ffmpeg -version
MP4Box -version
```

MakeMKV and MediaInfo can be installed separately using their official macOS installers.

### About DVD copy protection (CSS)

Some commercial DVD-Video discs use Content Scramble System (CSS) encryption. `libdvdcss` is a library used by compatible DVD-reading software to access CSS-protected DVD content.

Install it with Homebrew if it is not already present:

```bash
brew install libdvdcss
```

Installing `libdvdcss` does not add a universal DVD decryption feature to every application and does not guarantee that FFmpeg can open and decrypt a protected DVD directly. The result depends on how each application was built and which DVD-reading libraries it uses.

**Recommended procedure for a CSS-protected DVD-Video disc:**

1. Insert the disc and open it with MakeMKV.
2. Check that MakeMKV can read the disc and display its titles, chapters and audio streams.
3. Select the title containing the intended recording and extract it to MKV, keeping the original audio stream without re-encoding.
4. If MakeMKV cannot read the disc, stop and resolve the disc-reading/protection issue before proceeding. Do not assume that installing `libdvdcss` alone will fix it.
5. Inspect the extracted MKV with FFprobe or MediaInfo, then continue with the audio-stream selection and extraction steps in this guide.

The ability to read a protected disc depends on the application, its build and the protection present on that disc. Verify that the title and audio stream are accessible before continuing.

**DVD-Audio is different:** `libdvdcss` handles CSS; it does not handle CPPM (Content Protection for Prerecorded Media). A DVD-Audio disc containing an `AUDIO_TS` folder and `.AOB` files may require a DVD-Audio-specific extractor with CPPM support. Do not assume that `libdvdcss`, MakeMKV or FFmpeg alone can read or decrypt DVD-Audio content. The VIDEO_TS/MakeMKV procedure in this guide applies to DVD-Video, not automatically to DVD-Audio.

Use these tools only with discs and content you are legally entitled to access, and comply with the laws applicable in your country.

## 2. DVD Source Structure

A DVD source can be provided in either of these formats:

- A DVD ISO image.
- A DVD folder containing the `VIDEO_TS` directory.

A typical DVD folder structure contains:

- `.IFO` files, which contain navigation and title information.
- `.BUP` files, which are backup copies of IFO files.
- `.VOB` files, which contain the DVD video, audio and subtitle data.

DVD titles may span multiple VOB files. Do not assume that an individual VOB file represents a complete album or recording.

## 3. Identify the Correct DVD Title

Before extracting audio, identify the DVD title containing the complete album, concert or live recording.

Use MakeMKV to inspect the DVD structure and identify the relevant title, its duration, chapters and available audio streams.

When necessary, extract the selected title to an intermediate MKV file, preserving the original audio stream without re-encoding.

Do not assume that the longest title is automatically the correct one. Compare the available titles, durations and chapter structure with the actual recording.

## 4. Identify the Correct Audio Stream

Inspect the selected DVD title using MediaInfo or FFprobe.

For example:

```bash
ffprobe -hide_banner -i "DVD_Title.mkv"
```

Identify the correct audio stream and record:

- Audio stream index.
- Audio codec (PCM, AC3, DTS or another supported format).
- Sample rate.
- Bit depth, when available.
- Number of channels.
- Channel layout.

Make sure that the selected stream corresponds to the intended original audio track.

## 5. Determine the Exact Track Timecodes

Identify the beginning and duration of every musical track.

DVD chapter boundaries can provide useful reference points, but they do not necessarily correspond exactly to the beginning and end of individual songs.

Use the correct DVD title and chapter structure, together with the actual recording, to establish the exact track boundaries.

Prepare a complete track list containing:

- Track number.
- Actual track title.
- Exact start timecode.
- Exact duration.

Do not round, estimate or manually adjust the supplied timecodes.

Example format:

| Track | Title | Start timecode | Duration |
|---|---|---|---|
| 01 | [Actual Track Title] | HH:MM:SS.mmm | HH:MM:SS.mmm |
| 02 | [Actual Track Title] | HH:MM:SS.mmm | HH:MM:SS.mmm |

## 6. Extract and Split Audio into ALAC Tracks

Use FFmpeg to extract the selected audio stream and split it into individual tracks according to the exact supplied timecodes.

DVD audio is stored in its original disc codec, not ALAC, so it must be decoded and encoded into ALAC. This is a lossless conversion that preserves the decoded PCM audio samples without loss of audio quality.

Preserve the original sample rate, channel configuration and bit depth whenever supported by the source and ALAC encoding. Do not force a fixed sample rate or channel count: let FFmpeg retain the selected source stream's properties unless a specific conversion is explicitly required.

Avoid unnecessary intermediate audio conversions. Encode each track directly from the selected DVD title into ALAC in an MP4 container.

Example command (replace the stream index, timecodes and title with the values identified for the disc):

```bash
ffmpeg -hide_banner -y \\
-i "DVD_Title.mkv" \\
-ss HH:MM:SS.mmm \\
-t HH:MM:SS.mmm \\
-map 0:<audio_stream_index> \\
-c:a alac \\
-movflags use_metadata_tags \\
-movie_timescale 1000 \\
-write_btrt 1 \\
-metadata title="[Actual Track Title]" \\
-vn -sn -dn \\
"01 - [Actual Track Title].mp4"
```

The three FFmpeg options above configure MP4 metadata/timing and bitrate information; they do not change the ALAC encoding into a lossy format. Keep the output as `.mp4`.

## 7. Remux the ALAC Tracks Using MP4Box

Use MP4Box to remux each resulting audio file into an MP4 container.

The required MP4 brand configuration is:

- `major_brand: isom`
- `compatible_brands: isomiso2mp41`

Example command:

```bash
MP4Box -brand isom -rb "M4A " -ab iso2 -ab mp41 \
-out "01 - [Actual Track Title]_remuxed.mp4" \
"01 - [Actual Track Title].mp4"
```

Repeat this operation for every track.

MP4Box must only remux the existing ALAC audio stream. It must not re-encode or otherwise convert the audio.

## 8. Final Verification

Check all resulting files to ensure that:

- All tracks are present and in the correct order.
- The audio codec is ALAC (Apple Lossless).
- The original sample rate and channel configuration are preserved.
- The original bit depth is preserved whenever supported.
- All track durations match the supplied timecodes.
- Playback is correct.
- The MP4 container has the required brand configuration:
  - `major_brand: isom`
  - `compatible_brands: isomiso2mp41`

You can inspect the resulting files using MediaInfo, FFprobe or LosslessCut.

## 9. Final Filename Extension

The final files must retain the `.mp4` extension. Each file is an MP4 container containing ALAC audio.

Do not rename the final files to `.m4a`: this workflow deliberately uses `.mp4` as the final extension for both DVD and Blu-ray outputs.

No further audio conversion, re-encoding or remuxing is required after the MP4Box step.

## 10. AI Instructions

You can use ChatGPT or another AI assistant to generate all the necessary processing commands for your DVD.

Provide the AI with:

- The URL of this GitHub repository, so it can read and follow the project instructions.
- The local path to the DVD ISO image or `VIDEO_TS` folder.
- The selected DVD title and its source file, if already extracted.
- The selected audio stream information.
- The output folder.
- The actual track titles.
- The exact start timecodes and durations for every track.

Ask the AI to generate one complete, ready-to-run sequence of Terminal commands that processes the entire album automatically.

The AI must provide all commands directly in the conversation, in a single copyable code block. No Python files, shell scripts, external files or downloads should be required.

The commands must:

- Use the correct DVD title and audio stream.
- Extract and split the audio using the exact supplied timecodes and durations.
- Encode each resulting track in ALAC, where required.
- Use MP4Box exclusively to remux each track without audio re-encoding.
- Apply the required MP4 brand configuration:
  - `major_brand: isom`
  - `compatible_brands: isomiso2mp41`
- Save the remuxed files with a temporary `_remuxed.mp4` suffix.
- Include error handling and stop if a command fails.
- Never invent missing information, approximate timecodes or silently select a different title or audio stream.
- Leave the final files with the `.mp4` extension; do not rename them to `.m4a`.

The AI must also provide clear instructions for copying and pasting the commands directly into macOS Terminal and verifying the resulting files.

**Important:** Correct DVD title selection, audio stream identification and exact track timecodes are essential for obtaining the intended results. If any required information is missing, the AI must ask for clarification before generating the commands.
