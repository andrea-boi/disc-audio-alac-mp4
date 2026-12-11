# Disc Audio to ALAC in MP4

This project provides workflows for extracting audio from Blu-ray Discs and DVDs, splitting complete albums, concerts or live recordings into individual tracks, encoding them in Apple Lossless (ALAC), and remuxing the resulting files into standard MP4 containers.

The goal is to preserve the original audio content and quality while creating individual ALAC tracks with accurate durations and metadata.

**Audio format scope:** The workflows described in this project are intended for stereo audio. Multichannel formats, including Dolby Atmos, have not been tested and are outside the scope of the documented procedure. For Dolby Atmos or other multichannel formats, preserving the original audio stream instead of converting it to ALAC may be appropriate, but that requires a separate workflow and verification of container and playback compatibility.

## Disclaimer and Intended Use

This repository provides documentation, instructions and workflows only. It does not host, distribute or provide links to copyrighted movies, music, disc images, audio files or other protected content.

The tools and procedures described here are intended solely for making a personal private copy of discs that you lawfully own or are otherwise authorized to copy, where permitted by applicable law. You are responsible for ensuring that your use complies with copyright law and any other applicable regulations. No permission to reproduce, distribute or share copyrighted material is granted by this repository.

## Supported Disc Formats

This project supports two separate workflows:

### Blu-ray
Supports Blu-ray ISO images and BDMV folder structures. FFmpeg uses `libbluray` support to access Blu-ray playlists (MPLS) and their associated audio streams, helping identify the correct source and exact track boundaries.

See [Blu-ray Guide](Blu-ray/BLURAY_GUIDE.md).

### DVD
Supports DVD ISO images and VIDEO_TS folder structures. The workflow uses DVD titles, IFO information and chapter boundaries to identify the correct audio source and track divisions.

See [DVD Guide](DVD-A/DVD_GUIDE.md).

## Audio Processing

Both workflows use:

- **FFmpeg** for audio extraction, track splitting and ALAC encoding.
- **libbluray** for Blu-ray playlist access through FFmpeg (Blu-ray workflow only).
- **MP4Box (GPAC)** for remuxing the resulting audio files into MP4 containers without re-encoding.

The required MP4 brand configuration is:

- `major_brand: isom`
- `compatible_brands: isomiso2mp41`

DVD and Blu-ray audio is stored in its original disc codec, not ALAC, so it must be decoded and encoded into ALAC. This is a lossless conversion that preserves the decoded PCM audio samples without loss of audio quality.
Each track must be split using the exact start timecodes and durations supplied from the correct Blu-ray playlist or DVD chapter structure.
Once the ALAC tracks have been created, no further audio conversion or re-encoding is permitted. MP4Box must only remux the existing ALAC audio stream into the MP4 container.
The resulting files must retain the .mp4 extension until the remuxing process is complete. They can then be manually renamed to .m4a in Finder. This is only a filename extension change and does not modify the audio or container

## Credits

If you use, modify or redistribute this project, attribution to the original repository is appreciated.

**Original project:** [disc-audio-alac-mp4](https://github.com/andrea-boi/disc-audio-alac-mp4)

Please retain the original copyright notice and MIT License when redistributing this project or substantial portions of it.
