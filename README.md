# Audio Converter

**Audio Converter** is a desktop application built with Python and PySide6 for converting audio files using FFmpeg and comparing music libraries using metadata analysis via FFprobe.

## Main Features

### Converter
- **Format Support:** Supports conversion between `.mp3`, `.wav`, `.flac`, `.m4a`
- **Quality Control:** Adjustable bitrate for lossy formats (128k - 320k)
- **Process Control:** Real-time progress bar

### Comparator
- **Folder Comparison:** Scans two different directories to find duplicates and unique tracks
- **Smart Matching:** Compares files based on **metadata** (Artist, Title, Duration) rather than filenames
- **Detailed Report:** View tables of matched tracks and unique files for each folder

## Requirements

- **Python 3.10+**
- **PySide6**
- **FFmpeg & FFprobe**

### Important note on FFmpeg
This application requires external binaries to function. You must have `ffmpeg.exe` and `ffprobe.exe` installed.

1.  Download FFmpeg (Full Build).
2.  Place `ffmpeg.exe` and `ffprobe.exe` in the same folder as your python script, **OR** add them to your system `PATH`.
3.  *Note: `ffprobe.exe` is strictly required for the Comparator tab to work.*


## Installation

1. Clone the repository or extract the files:
```
git clone https://github.com/Spacecatttt/AudioConverter.git
cd AudioConverter
```

2. Install the requirements:
```
pip install -r requirements.txt
```

3. Run the application:
```
python app/app.py
```

## Troubleshooting

- **"FFmpeg not found"** - Ensure ffmpeg.exe is in the script folder or added to Windows PATH.
- **"FFprobe not found"** - The Comparator tab needs ffprobe.exe. It usually comes in the same zip file as FFmpeg. Place it next to the script.
