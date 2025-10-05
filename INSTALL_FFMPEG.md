# 📦 Installing FFmpeg on Windows

FFmpeg is required for Aether Edit to process videos. Follow these steps to install it:

## Quick Installation Guide

### Step 1: Download FFmpeg

1. Go to **[https://www.gyan.dev/ffmpeg/builds/](https://www.gyan.dev/ffmpeg/builds/)**
2. Download the **"ffmpeg-release-full.7z"** (under "release builds")
3. Or use this direct link: [ffmpeg-release-full.7z](https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-full.7z)

### Step 2: Extract the Files

1. Extract the downloaded `.7z` file (you may need [7-Zip](https://www.7-zip.org/) to extract it)
2. Move the extracted folder to a permanent location, for example:
   - `C:\ffmpeg`
   - The folder should contain subfolders like `bin`, `doc`, `presets`

### Step 3: Add FFmpeg to System PATH

1. **Open System Environment Variables**:
   - Press `Windows Key + R`
   - Type `sysdm.cpl` and press Enter
   - Click the **"Advanced"** tab
   - Click **"Environment Variables"** button

2. **Edit the PATH variable**:
   - Under "System variables", find and select **"Path"**
   - Click **"Edit"**
   - Click **"New"**
   - Add the path to the `bin` folder, for example: `C:\ffmpeg\bin`
   - Click **"OK"** on all windows

### Step 4: Verify Installation

1. Open a **new** Command Prompt or PowerShell window
2. Run the command:
   ```bash
   ffmpeg -version
   ```
3. You should see version information displayed

### Step 5: Restart Aether Edit

1. Close the Flask application (press `Ctrl+C` in the terminal where it's running)
2. Restart it:
   ```bash
   python app.py
   ```
3. Refresh the browser at `http://localhost:5000`
4. The warning banner should disappear if FFmpeg was installed correctly

## Alternative: Using Package Manager (Chocolatey)

If you have Chocolatey installed:

```bash
choco install ffmpeg
```

## Alternative: Using Winget

If you're on Windows 10/11 with winget:

```bash
winget install ffmpeg
```

## Troubleshooting

### "FFmpeg not recognized" after installation
- Make sure you restarted your Command Prompt/PowerShell after adding to PATH
- Verify the PATH points to the `bin` folder (where `ffmpeg.exe` is located)
- Try logging out and back in, or restarting your computer

### Can't extract .7z files
- Download and install [7-Zip](https://www.7-zip.org/)
- Or download the `.zip` version from the FFmpeg website

### Still not working
1. Open Command Prompt as Administrator
2. Navigate to your ffmpeg bin folder: `cd C:\ffmpeg\bin`
3. Try running: `.\ffmpeg.exe -version`
4. If this works but `ffmpeg -version` doesn't, there's an issue with your PATH

## What Does FFmpeg Do?

FFmpeg is a powerful multimedia framework that can:
- Convert video and audio formats
- Resize and crop videos
- Apply filters and effects
- Extract audio from video
- Combine multiple videos
- And much more!

It's the backbone that makes Aether Edit's video processing possible.

## Need More Help?

- Official FFmpeg website: https://ffmpeg.org/
- FFmpeg documentation: https://ffmpeg.org/documentation.html
- Windows builds by gyan.dev: https://www.gyan.dev/ffmpeg/builds/

---

Once FFmpeg is installed, you'll be able to use all of Aether Edit's features! 🎬

