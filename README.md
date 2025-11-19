# 🎬 Aether Edit - AI-Powered Video Editor

A modern, web-based video editor that uses artificial intelligence to analyze videos and execute editing commands through natural language. Built with Flask, OpenAI Whisper, and Google Gemini AI.

## ✨ Features

- **🤖 AI-Powered Analysis**: Automatically analyzes video content, detects scenes, and transcribes audio
- **💬 Natural Language Editing**: Edit videos by simply describing what you want in plain English
- **🎨 Modern UI**: Beautiful, intuitive interface with drag-and-drop video upload
- **⚡ Real-Time Preview**: See your edits immediately in the browser
- **🎯 Smart Command Generation**: AI automatically generates the appropriate FFmpeg commands
- **📊 Video Intelligence**: Get AI suggestions based on your video's content

## 🚀 Quick Start

### Prerequisites

- Python 3.10 or higher
- FFmpeg installed and available in PATH
- FFprobe (comes with FFmpeg)
- Google Gemini API key

### Installation

1. **Clone or navigate to the project directory**:
   ```bash
   cd "D:\Aether edit"
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Install FFmpeg** (REQUIRED):
   
   **Quick Install (Choose one method):**
   
   - **Option A**: Double-click `install_ffmpeg.bat` (easiest!)
   - **Option B**: If you have Chocolatey: `choco install ffmpeg`
   - **Option C**: If you have Winget: `winget install ffmpeg`
   - **Option D**: Manual installation (see [INSTALL_FFMPEG.md](INSTALL_FFMPEG.md))
   
   After installation, verify by running: `ffmpeg -version`

4. **Set up your API key**:
   - Make sure `api_key.py` contains your Google Gemini API key:
     ```python
     API_KEY = "your-api-key-here"
     ```

5. **Run the application**:
   ```bash
   python app.py
   ```

6. **Open your browser**:
   - Navigate to http://localhost:5000

## 🎯 How to Use

1. **Upload a Video**:
   - Drag and drop a video file onto the upload area
   - Or click the upload area to browse for a file
   - Supported formats: MP4, AVI, MOV, MKV, WebM

2. **Analyze (Optional)**:
   - Click "Analyze Video with AI" to get intelligent suggestions
   - The AI will detect scenes, transcribe audio, and provide creative editing ideas

3. **Edit with Natural Language**:
   - Type your editing request in the chat, for example:
     - "Make the video black and white"
     - "Speed up the video 2x"
     - "Resize to 720p"
     - "Extract the audio as MP3"
     - "Add a fade in and fade out effect"

4. **Preview & Download**:
   - Your edited video appears in the player immediately
   - Continue editing or download the result

## 💡 Example Commands

- "Speed up the video 2 times"
- "Convert to black and white"
- "Resize to 1280x720"
- "Add a fade in effect at the start"
- "Extract audio from this video"
- "Trim the first 10 seconds"
- "Add a blur effect"
- "Rotate 90 degrees clockwise"

## 🛠️ Technology Stack

- **Backend**: Flask (Python web framework)
- **AI Models**: 
  - Google Gemini AI (command generation & suggestions)
  - OpenAI Whisper (audio transcription)
- **Video Processing**: FFmpeg
- **Scene Detection**: PySceneDetect
- **Frontend**: Vanilla JavaScript, HTML5, CSS3

## 📁 Project Structure

```
Aether edit/
├── app.py                  # Flask backend server
├── ai_editor.py            # Original CLI version
├── api_key.py              # API key configuration
├── instructions.json       # Pre-defined FFmpeg commands
├── requirements.txt        # Python dependencies
├── templates/
│   └── index.html         # Main web interface
├── uploads/               # Uploaded videos (created automatically)
└── outputs/              # Processed videos (created automatically)
```

## 🎨 Features in Detail

### AI Video Analysis
- Extracts technical metadata (duration, resolution, codec)
- Detects scene changes automatically
- Transcribes spoken content
- Generates contextual editing suggestions

### Smart Command Matching
- Matches user requests to optimized FFmpeg commands
- Falls back to AI-generated commands for custom requests
- Handles complex multi-step operations

### Live Preview
- Real-time video playback in browser
- Immediate feedback on edits
- Seamless transition between original and edited versions

## ⚙️ Configuration

### Upload Limits
Maximum file size: 500MB (configurable in `app.py`)

### Supported Video Formats
- MP4, AVI, MOV, MKV, WebM

### Whisper Model
Default: "tiny" (fastest, good accuracy)
Can be changed to: base, small, medium, large

## 🐛 Troubleshooting

### "FFmpeg not found" error
- Ensure FFmpeg is installed and in your system PATH
- Test by running `ffmpeg -version` in terminal

### "API Key not found" error
- Check that `api_key.py` exists and contains a valid API_KEY

### Video won't upload
- Check file size (must be under 500MB)
- Ensure file format is supported
- Check browser console for errors

### Whisper import error
- Make sure you have `openai-whisper` installed (not the database package)
- Run: `pip uninstall whisper -y && pip install openai-whisper`

## 🔒 Security Notes

- Keep your `api_key.py` file private
- Don't commit API keys to version control
- Consider adding `.env` file support for production

## Submissions

Watch the demo video:

https://github.com/user-attachments/assets/9abeeb93-ca70-4884-a311-264b66fcec20



## 📝 License

This project is for educational and personal use.

## 🤝 Contributing

Feel free to fork, modify, and improve this project!

## 💬 Support

For issues or questions, check the troubleshooting section or review the code comments.

---

Made with ❤️ using AI and Python

