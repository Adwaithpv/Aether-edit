import os
import json
import subprocess
import tempfile
import shutil
from flask import Flask, render_template, request, jsonify, send_from_directory, url_for
from flask_cors import CORS
from werkzeug.utils import secure_filename
import google.generativeai as genai
import api_key
from scenedetect import open_video, SceneManager
from scenedetect.detectors import ContentDetector
import whisper

app = Flask(__name__)
CORS(app)

# Check if FFmpeg is available
def find_ffmpeg():
    """Find FFmpeg installation, even if not in PATH."""
    # First, check if it's in PATH
    ffmpeg_path = shutil.which('ffmpeg')
    ffprobe_path = shutil.which('ffprobe')
    
    if ffmpeg_path and ffprobe_path:
        return True, ffmpeg_path, ffprobe_path
    
    # Check common WinGet installation location
    import glob
    winget_pattern = os.path.join(
        os.environ.get('LOCALAPPDATA', ''),
        'Microsoft', 'WinGet', 'Packages', 'Gyan.FFmpeg*', 'ffmpeg*', 'bin'
    )
    
    for path in glob.glob(winget_pattern):
        ffmpeg_exe = os.path.join(path, 'ffmpeg.exe')
        ffprobe_exe = os.path.join(path, 'ffprobe.exe')
        if os.path.exists(ffmpeg_exe) and os.path.exists(ffprobe_exe):
            # Add to PATH for this session
            os.environ['PATH'] = path + os.pathsep + os.environ.get('PATH', '')
            return True, ffmpeg_exe, ffprobe_exe
    
    # Check other common locations
    common_paths = [
        r'C:\ffmpeg\bin',
        r'C:\Program Files\ffmpeg\bin',
        os.path.join(os.environ.get('USERPROFILE', ''), 'ffmpeg', 'bin')
    ]
    
    for path in common_paths:
        ffmpeg_exe = os.path.join(path, 'ffmpeg.exe')
        ffprobe_exe = os.path.join(path, 'ffprobe.exe')
        if os.path.exists(ffmpeg_exe) and os.path.exists(ffprobe_exe):
            os.environ['PATH'] = path + os.pathsep + os.environ.get('PATH', '')
            return True, ffmpeg_exe, ffprobe_exe
    
    return False, None, None

FFMPEG_AVAILABLE, FFMPEG_PATH, FFPROBE_PATH = find_ffmpeg()

# Configure upload folders
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'webm'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size

# Create necessary directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Configure Gemini AI
try:
    genai.configure(api_key=api_key.API_KEY)
except AttributeError:
    print("Error: API_KEY not found")

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def load_instructions():
    try:
        with open('instructions.json', 'r') as f:
            content = f.read().strip()
            if not content:
                return []
            # Support both JSON Lines and JSON array formats
            if content.lstrip().startswith('['):
                return json.loads(content)
            return [json.loads(line) for line in content.splitlines() if line.strip()]
    except FileNotFoundError:
        return []

def get_video_info(video_path):
    command = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", video_path
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode == 0:
        return json.loads(result.stdout)
    return None

def find_scenes(video_path):
    try:
        video = open_video(video_path)
        scene_manager = SceneManager()
        scene_manager.add_detector(ContentDetector())
        scene_manager.detect_scenes(video, show_progress=False)
        scene_list = scene_manager.get_scene_list()
        return [(s[0].get_timecode(), s[1].get_timecode()) for s in scene_list]
    except Exception as e:
        print(f"Warning: Could not process scenes: {e}")
        return []

def transcribe_audio(video_path):
    temp_audio_path = "temp_audio_for_transcription.wav"
    try:
        command = f'ffmpeg -i "{video_path}" -vn -acodec pcm_s16le -ar 16000 -ac 1 -y "{temp_audio_path}"'
        subprocess.run(command, shell=True, check=True, capture_output=True)
        
        model = whisper.load_model("tiny")
        result = model.transcribe(temp_audio_path, fp16=False)
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)
        return result['text']
    except Exception as e:
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)
        print(f"Warning: Could not transcribe audio: {e}")
        return "No speech detected or an error occurred."

def analyze_visual_content_with_vision(video_path):
    """Actually extract frames and analyze with Gemini Vision API."""
    import PIL.Image
    
    frames_dir = "temp_frames"
    os.makedirs(frames_dir, exist_ok=True)
    frame_paths = []
    
    try:
        # Extract 3 key frames (start, middle, end)
        duration_cmd = f'ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "{video_path}"'
        duration_result = subprocess.run(duration_cmd, shell=True, capture_output=True, text=True)
        duration = float(duration_result.stdout.strip())
        
        # Extract frames at 10%, 50%, 90% of video
        frame_times = [duration * 0.1, duration * 0.5, duration * 0.9]
        
        for i, time_pos in enumerate(frame_times):
            frame_path = os.path.join(frames_dir, f'frame_{i}.jpg')
            extract_cmd = f'ffmpeg -ss {time_pos} -i "{video_path}" -vframes 1 -q:v 2 -y "{frame_path}"'
            subprocess.run(extract_cmd, shell=True, check=True, capture_output=True)
            
            if os.path.exists(frame_path):
                frame_paths.append(frame_path)
        
        if not frame_paths:
            return None
        
        # Load images (with proper file handling for Windows)
        images = []
        for frame_path in frame_paths:
            # Open, load into memory, then close the file handle
            img = PIL.Image.open(frame_path)
            img.load()  # Force load into memory
            images.append(img)
        
        # Try different Gemini models with vision capability
        vision_prompt = """
        You are analyzing frames from a video. Provide a detailed analysis:
        
        1. MAIN SUBJECTS: What/who is in the video (people, objects, animals, text)
        2. SETTING: Location type (indoor/outdoor, specific place, background elements)
        3. ACTIONS: What's happening (movement, activities, events)
        4. VISUAL STYLE: Colors, lighting, composition, camera work
        5. MOOD/TONE: Overall feel (professional/casual, bright/dark, energetic/calm)
        6. CONTENT TYPE: Best guess (vlog, tutorial, product demo, action, presentation, etc.)
        
        Be specific and detailed. Focus on what an editor needs to know.
        """
        
        # Try multiple model names (Gemini 2.x with vision support)
        model_names = [
            'gemini-2.5-flash',  # Fast and efficient
            'gemini-2.5-pro',     # Best quality
            'gemini-flash-latest',  # Alias for latest flash
            'gemini-pro-latest',    # Alias for latest pro
            'gemini-2.0-flash',     # Fallback
            'models/gemini-2.5-flash',
            'models/gemini-2.5-pro'
        ]
        
        for model_name in model_names:
            try:
                print(f"Trying vision model: {model_name}")
                model = genai.GenerativeModel(model_name)
                response = model.generate_content([vision_prompt] + images)
                result = response.text
                print(f"✅ Success with {model_name}")
                
                # Close image objects to release file handles
                for img in images:
                    try:
                        img.close()
                    except:
                        pass
                
                # Cleanup temp files
                import time
                time.sleep(0.1)  # Brief delay for Windows file handles
                for frame_path in frame_paths:
                    try:
                        if os.path.exists(frame_path):
                            os.remove(frame_path)
                    except:
                        pass
                try:
                    if os.path.exists(frames_dir):
                        os.rmdir(frames_dir)
                except:
                    pass
                
                return result
                
            except Exception as e:
                print(f"❌ Failed with {model_name}: {str(e)[:100]}")
                continue
        
        # All models failed
        print("⚠️ All vision models failed")
        return None
        
    except Exception as e:
        print(f"Frame extraction error: {e}")
        return None
    finally:
        # Cleanup frames (best effort - Windows file locking can be tricky)
        try:
            import time
            time.sleep(0.2)  # Give Windows time to release file handles
            for frame_path in frame_paths:
                try:
                    if os.path.exists(frame_path):
                        os.remove(frame_path)
                except:
                    pass
            try:
                if os.path.exists(frames_dir) and os.path.isdir(frames_dir):
                    os.rmdir(frames_dir)
            except:
                pass
        except:
            pass

def analyze_visual_content(video_path, info, scenes, transcript):
    """Provide intelligent content analysis - tries vision first, falls back to metadata."""
    
    # FIRST: Try actual vision analysis (the killer feature!)
    print("🔍 Attempting VISUAL CONTENT ANALYSIS with AI Vision...")
    vision_result = analyze_visual_content_with_vision(video_path)
    
    if vision_result:
        print("✅ Visual analysis successful!")
        return f"""
🎥 VISUAL CONTENT ANALYSIS (AI Vision):

{vision_result}

This analysis was generated by AI actually "seeing" your video frames.
"""
    
    # FALLBACK: If vision fails, use intelligent metadata analysis
    print("⚠️ Vision analysis unavailable, using metadata analysis...")
    
    try:
        # Extract video characteristics
        duration = float(info['format']['duration'])
        width = info['streams'][0].get('width', 'Unknown')
        height = info['streams'][0].get('height', 'Unknown')
        fps = info['streams'][0].get('avg_frame_rate', '30/1')
        
        # Calculate FPS
        try:
            if '/' in str(fps):
                num, denom = fps.split('/')
                fps_value = float(num) / float(denom)
            else:
                fps_value = float(fps)
        except:
            fps_value = 30.0
        
        # Analyze scene count
        scene_count = len(scenes)
        if scene_count == 0:
            scene_analysis = "SINGLE CONTINUOUS SHOT - no cuts detected. This is a unified piece of footage perfect for dramatic enhancement through timing, color grading, and transitions."
        elif scene_count == 1:
            scene_analysis = "ONE SCENE - minimal cutting. Cohesive footage that flows naturally."
        elif scene_count < 5:
            scene_analysis = f"{scene_count} SCENES - moderate pacing with deliberate cuts."
        elif scene_count < 10:
            scene_analysis = f"{scene_count} SCENES - dynamic editing with regular cuts."
        else:
            scene_analysis = f"{scene_count} SCENES - fast-paced, high-energy editing style."
        
        # Analyze duration
        if duration < 10:
            duration_analysis = "VERY SHORT clip - quick moment or snippet. Ideal for social media, loops, or b-roll."
        elif duration < 30:
            duration_analysis = "SHORT clip - perfect length for focused content, demos, or quick messages."
        elif duration < 60:
            duration_analysis = "MEDIUM length - good for tutorials, explanations, or detailed content."
        elif duration < 180:
            duration_analysis = "LONGER content - suitable for in-depth coverage, stories, or presentations."
        else:
            duration_analysis = "EXTENDED content - full-length material requiring audience commitment."
        
        # Analyze resolution
        if width >= 3840:
            res_analysis = "4K ULTRA HD - exceptional quality, professional-grade footage. Can be downscaled for various platforms."
        elif width >= 1920:
            res_analysis = "FULL HD 1080p - high quality, industry standard. Excellent for all platforms."
        elif width >= 1280:
            res_analysis = "HD 720p - good quality, widely compatible. Suitable for most online content."
        else:
            res_analysis = "SD/Lower resolution - consider upscaling or using for artistic effect."
        
        # Analyze frame rate
        if fps_value >= 60:
            fps_analysis = "HIGH FRAME RATE (60+ fps) - smooth motion, great for action, sports, or slow-motion potential."
        elif fps_value >= 30:
            fps_analysis = "STANDARD FRAME RATE (30fps) - normal cinematic feel, versatile for all content."
        elif fps_value >= 24:
            fps_analysis = "CINEMATIC FRAME RATE (24fps) - traditional film look, artistic and deliberate."
        else:
            fps_analysis = "LOW FRAME RATE - may appear choppy or be intentionally stylized."
        
        # Analyze audio content
        if transcript and len(transcript) > 50:
            audio_analysis = f"AUDIO DETECTED - spoken content present. Transcript preview: '{transcript[:150]}...'"
            if "music" in transcript.lower() or "sound" in transcript.lower():
                audio_analysis += " May contain music or sound effects."
        elif transcript and len(transcript) > 10:
            audio_analysis = f"MINIMAL AUDIO - brief or sparse content: '{transcript[:100]}'"
        else:
            audio_analysis = "NO SIGNIFICANT AUDIO or silent content. Consider adding music or voiceover."
        
        # Determine content type based on characteristics
        content_type = "General video content"
        if scene_count == 0 and duration < 30:
            content_type = "Short continuous shot - likely b-roll, establishing shot, or artistic piece"
        elif scene_count == 0 and duration > 30:
            content_type = "Long continuous shot - possibly interview, presentation, or deliberate cinematography"
        elif scene_count > 20 and duration < 60:
            content_type = "Fast-paced montage or action sequence"
        elif scene_count < 3 and transcript and len(transcript) > 100:
            content_type = "Talking head, tutorial, or presentation format"
        elif fps_value >= 60:
            content_type = "High-motion content - sports, action, or gaming footage"
        
        # Compile comprehensive analysis
        analysis = f"""
CONTENT CHARACTERISTICS:

Duration: {duration:.1f} seconds - {duration_analysis}

Resolution: {width}x{height} - {res_analysis}

Frame Rate: {fps_value:.1f}fps - {fps_analysis}

Scene Structure: {scene_analysis}

Audio Content: {audio_analysis}

Likely Content Type: {content_type}

EDITING OPPORTUNITIES:
"""
        
        # Add specific suggestions based on analysis
        if scene_count == 0:
            analysis += """
• SINGLE SHOT ADVANTAGE: Perfect canvas for dramatic transformation
  - Slow motion will add weight and drama (try 0.7x-0.8x)
  - Color grading will have consistent effect throughout
  - Contrast/saturation will enhance without jarring changes
  - Fades will frame the moment beautifully
"""
        
        if duration < 20:
            analysis += """
• SHORT DURATION: Every second counts
  - Consider extending with slow motion for more impact
  - Keep effects punchy and immediate
  - Perfect for social media and quick consumption
"""
        
        if fps_value >= 60:
            analysis += """
• HIGH FPS: Smooth motion capture
  - Excellent for slow motion effects (can slow to 0.5x and still look smooth)
  - Action and movement will remain fluid
"""
        
        if int(width) < 1920:
            analysis += """
• RESOLUTION NOTE: Consider upscaling to 1080p for modern platforms
"""
        
        return analysis.strip()
        
    except Exception as e:
        print(f"Warning: Could not analyze content: {e}")
        return "Content analysis unavailable - using basic technical data only."

def get_ai_suggestions(analysis_report):
    # Load available instructions to ensure suggestions match what's available
    instructions = load_instructions()
    available_actions = [item['instruction'] for item in instructions]
    
    # Also include common simple actions that can be generated
    common_actions = [
        "Speed up video 2x",
        "Slow down to 0.5x",
        "Slow down to 0.7x",
        "Black and white",
        "Increase saturation",
        "Increase brightness", 
        "Increase contrast",
        "Decrease brightness",
        "Resize to 720p",
        "Resize to 1080p",
        "Resize to 480p",
        "Add fade in and fade out",
        "Add fade in",
        "Add fade out",
        "Rotate 90 degrees clockwise",
        "Rotate 180 degrees",
        "Make it cinematic",
        "Optimize for Instagram",
        "Make it vintage",
        "Make it professional"
    ]
    
    all_available = available_actions + common_actions
    actions_list = "\n".join([f"- {action}" for action in all_available])
    
    suggestion_prompt = f"""
    You are an expert, creative video editor. I have analyzed a video and here is the report:
    ---
    {analysis_report}
    ---
    
    AVAILABLE ACTIONS (ONLY suggest from this list):
    {actions_list}
    
    Based on this report, provide 3-5 creative and practical editing suggestions using ONLY the actions listed above.
    
    IMPORTANT CONTEXT:
    - If scene count is 0 or 1, this is a SINGLE CONTINUOUS SHOT - a creative opportunity!
    - Single shots can be transformed with: timing changes (slow motion), color grading (contrast/saturation), 
      smooth transitions (fades), or dynamic pacing
    - For continuous footage, focus on MAXIMIZING VISUAL IMPACT through enhancement rather than cutting
    
    For each suggestion:
    1. Provide a specific, actionable edit using the EXACT action name from the available list
    2. Explain WHY it works for THIS specific video
    3. Format each suggestion as: "**[ACTION]** - Explanation"
    4. Put the exact action command in square brackets so it can be clicked
    
    Example format:
    1. **[Speed up video 2x]** - This will create a more dynamic, engaging pace perfect for social media content.
    2. **[Increase contrast]** - Enhances visual depth and makes the subject pop against the background.
    
    Format as a numbered list. Be creative and inspiring, but ONLY use available actions!
    """
    
    try:
        model = genai.GenerativeModel('gemini-flash-latest')
        response = model.generate_content(suggestion_prompt)
        return response.text
    except Exception as e:
        print(f"Error getting AI suggestions: {e}")
        return "Could not generate suggestions."

def generate_ffmpeg_command(prompt, instructions, video_filename):
    formatted_instructions = ""
    for i, item in enumerate(instructions):
        formatted_instructions += f"{i+1}. Instruction: \"{item['instruction']}\"\n"

    matcher_prompt = f"""
    You are a command matching system. Find the best match for the user's request from the list below.
    The user's input video is named: "{video_filename}"
    Available instructions:
    ---
    {formatted_instructions}
    ---
    User's request: "{prompt}"
    Analyze the request.
    - If you find a match, respond with ONLY the instruction number (e.g., "5").
    - If no match, respond with ONLY the text "NO_MATCH".
    """

    try:
        model = genai.GenerativeModel('gemini-flash-latest')
        response = model.generate_content(matcher_prompt)
        match_result = response.text.strip()

        if match_result.isdigit():
            command_index = int(match_result) - 1
            if 0 <= command_index < len(instructions):
                command_template = instructions[command_index]['output']
                command = command_template.replace("input.mp4", f'"{video_filename}"')
                return command
        
        return generate_new_command(prompt, video_filename)

    except Exception as e:
        print(f"Error during AI matching: {e}")
        return None

def analyze_complexity(prompt):
    """Determine if a prompt is complex and should be broken down."""
    complexity_prompt = f"""
    You are a video editing workflow analyzer. Analyze this user request and determine if it's complex or simple.
    
    User request: "{prompt}"
    
    A request is COMPLEX if it:
    - Asks for multiple different effects (e.g., "speed up AND black and white AND fade")
    - Describes narrative/storytelling changes (e.g., "create transitions between scenes")
    - Requests advanced effects that need multiple steps
    - Mentions multiple video attributes to change
    
    A request is SIMPLE if it:
    - Asks for ONE specific effect (e.g., "speed up 2x")
    - Is a single operation (e.g., "resize to 720p")
    
    Respond with ONLY a JSON object in this exact format (no markdown, no code blocks):
    {{"is_complex": true/false, "reason": "brief explanation"}}
    """
    
    try:
        model = genai.GenerativeModel('gemini-flash-latest')
        response = model.generate_content(complexity_prompt)
        result_text = response.text.strip()
        # Remove any markdown code blocks if present
        result_text = result_text.replace('```json', '').replace('```', '').strip()
        result = json.loads(result_text)
        return result['is_complex']
    except:
        return False  # Default to simple if analysis fails

def get_preset_workflow(prompt):
    """Check if the request matches a known preset workflow."""
    prompt_lower = prompt.lower()
    
    presets = {
        'cinematic': {
            'steps': [
                {'step': 1, 'action': 'resize to 1080p', 'explanation': 'Ensures high definition quality for a professional look'},
                {'step': 2, 'action': 'slow down to 0.8x speed', 'explanation': 'Creates a more deliberate, dramatic pacing'},
                {'step': 3, 'action': 'increase contrast', 'explanation': 'Enhances visual depth and drama'},
                {'step': 4, 'action': 'add fade in and out', 'explanation': 'Professional transitions for a polished finish'}
            ],
            'summary': 'Creates a cinematic look with HD quality, deliberate pacing, dramatic contrast, and smooth fades'
        },
        'dramatic_single_shot': {
            'steps': [
                {'step': 1, 'action': 'slow down to 0.7x speed', 'explanation': 'Extends the footage and creates dramatic, deliberate pacing'},
                {'step': 2, 'action': 'increase contrast', 'explanation': 'Adds visual depth and separates foreground from background'},
                {'step': 3, 'action': 'increase saturation', 'explanation': 'Enhances colors to draw viewer attention'},
                {'step': 4, 'action': 'add fade in and out', 'explanation': 'Creates smooth entry and exit points for emotional impact'}
            ],
            'summary': 'Transforms a continuous shot into a dramatic, visually compelling sequence with extended duration and enhanced visual impact'
        },
        'action_continuous': {
            'steps': [
                {'step': 1, 'action': 'resize to 1080p', 'explanation': 'Ensures crisp detail for action content'},
                {'step': 2, 'action': 'increase contrast', 'explanation': 'Makes action pop with deeper shadows and brighter highlights'},
                {'step': 3, 'action': 'increase saturation', 'explanation': 'Vibrant colors for engaging, energetic feel'}
            ],
            'summary': 'Maximizes visual impact of continuous action footage with crisp detail, dramatic contrast, and vibrant colors'
        },
        'instagram': {
            'steps': [
                {'step': 1, 'action': 'speed up 1.5x', 'explanation': 'Makes content more engaging and fast-paced'},
                {'step': 2, 'action': 'increase saturation', 'explanation': 'Vibrant colors that pop on social media'},
                {'step': 3, 'action': 'resize to 1080p', 'explanation': 'Instagram-optimized quality'}
            ],
            'summary': 'Optimizes video for Instagram with fast pacing, vibrant colors, and proper resolution'
        },
        'professional': {
            'steps': [
                {'step': 1, 'action': 'resize to 1080p', 'explanation': 'Professional HD quality'},
                {'step': 2, 'action': 'increase brightness', 'explanation': 'Better visibility and clarity'},
                {'step': 3, 'action': 'add fade in and out', 'explanation': 'Smooth, professional transitions'}
            ],
            'summary': 'Creates a professional-looking video with HD quality, good visibility, and polished transitions'
        },
        'vintage': {
            'steps': [
                {'step': 1, 'action': 'black and white', 'explanation': 'Classic vintage film aesthetic'},
                {'step': 2, 'action': 'increase contrast', 'explanation': 'Enhances the classic film look'},
                {'step': 3, 'action': 'add fade in and out', 'explanation': 'Old-school cinematic transitions'}
            ],
            'summary': 'Creates a vintage film effect with black and white, high contrast, and classic fades'
        }
    }
    
    for preset_name, workflow in presets.items():
        if preset_name in prompt_lower:
            return workflow
    
    return None

def break_down_complex_request(prompt):
    """Break down a complex request into simple, sequential steps."""
    
    # First check for presets
    preset = get_preset_workflow(prompt)
    if preset:
        return preset
    
    breakdown_prompt = f"""
    You are a video editing workflow planner. Break down this complex request into simple, sequential steps.
    
    User request: "{prompt}"
    
    Create a workflow of 2-5 simple steps that can be executed one after another.
    Each step should be a SINGLE, simple operation using basic FFmpeg filters.
    
    Available simple operations:
    - Speed changes: "speed up 2x", "slow down 0.5x", "slow down to 0.7x"
    - Color effects: "black and white", "increase saturation", "increase brightness", "increase contrast"
    - Size: "resize to 720p", "resize to 1080p", "resize to 480p"
    - Orientation: "rotate 90 degrees clockwise", "rotate 180 degrees"
    - Transitions: "add fade in", "add fade out", "add fade in and out"
    
    DO NOT USE:
    - Crop operations (too complex without knowing dimensions)
    - Flip operations (inconsistent results)
    - Text overlays (font issues)
    
    Respond with ONLY a JSON object (no markdown, no code blocks):
    {{
        "steps": [
            {{"step": 1, "action": "simple description of first action", "explanation": "why this step"}},
            {{"step": 2, "action": "simple description of next action", "explanation": "why this step"}}
        ],
        "summary": "overall description of what will be achieved"
    }}
    
    Keep each action simple and achievable with basic FFmpeg filters.
    """
    
    try:
        model = genai.GenerativeModel('gemini-flash-latest')
        response = model.generate_content(breakdown_prompt)
        result_text = response.text.strip()
        # Remove any markdown code blocks if present
        result_text = result_text.replace('```json', '').replace('```', '').strip()
        result = json.loads(result_text)
        return result
    except Exception as e:
        print(f"Error breaking down request: {e}")
        return None

def generate_simple_command(action, video_filename):
    """Generate a single, simple FFmpeg command for one action."""
    
    # Handle special cases that need video info
    action_lower = action.lower()
    if 'crop' in action_lower and ('16:9' in action_lower or 'widescreen' in action_lower):
        # For 16:9 crop, use scale with force aspect ratio instead
        action = action.replace('crop to 16:9', 'resize to 16:9 aspect ratio').replace('crop 16:9', 'resize to 16:9 aspect ratio')
    
    generator_prompt = f"""
    Generate ONE simple FFmpeg command for this action: "{action}"
    
    Input file: "{video_filename}"
    
    STRICT RULES:
    - Use ONLY simple, well-supported filters: scale, setpts, hue, eq, fade, rotate, fps
    - Output ONLY the raw FFmpeg command (no markdown, no explanation)
    - Use format: ffmpeg -i "input.mp4" [filters] output.mp4
    - Create a descriptive output filename
    - For aspect ratio changes, use scale with setsar, NOT crop
    - AVOID crop filter - use scale instead
    
    EXAMPLES:
    - "speed up 2x" → ffmpeg -i "input.mp4" -filter:v "setpts=0.5*PTS" -filter:a "atempo=2.0" output_fast.mp4
    - "black and white" → ffmpeg -i "input.mp4" -vf "hue=s=0" output_bw.mp4
    - "resize to 720p" → ffmpeg -i "input.mp4" -vf "scale=1280:720" output_720p.mp4
    - "resize to 1080p" → ffmpeg -i "input.mp4" -vf "scale=1920:1080" output_1080p.mp4
    - "resize to 16:9 aspect ratio" → ffmpeg -i "input.mp4" -vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2" output_16x9.mp4
    - "add fade in and out" → ffmpeg -i "input.mp4" -vf "fade=in:0:30,fade=out:st=5:d=1" output_fade.mp4
    - "increase saturation" → ffmpeg -i "input.mp4" -vf "eq=saturation=1.5" output_saturated.mp4
    - "increase brightness" → ffmpeg -i "input.mp4" -vf "eq=brightness=0.1" output_bright.mp4
    - "increase contrast" → ffmpeg -i "input.mp4" -vf "eq=contrast=1.2" output_contrast.mp4
    - "rotate 90 degrees" → ffmpeg -i "input.mp4" -vf "transpose=1" output_rotated.mp4
    
    Generate command:
    """
    
    try:
        model = genai.GenerativeModel('gemini-flash-latest')
        response = model.generate_content(generator_prompt)
        command = response.text.strip()
        # Clean up any markdown formatting
        command = command.replace('```bash', '').replace('```', '').strip()
        return command
    except Exception as e:
        print(f"Error generating command: {e}")
        return None

def generate_new_command(prompt, video_filename):
    """Main command generation - handles both simple and complex requests."""
    # This is now just a wrapper for simple commands
    # Complex commands are handled by the new workflow system
    return generate_simple_command(prompt, video_filename)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/status', methods=['GET'])
def check_status():
    """Check if all required tools are available."""
    return jsonify({
        'ffmpeg_available': FFMPEG_AVAILABLE,
        'api_key_configured': hasattr(api_key, 'API_KEY') and api_key.API_KEY
    })

@app.route('/upload', methods=['POST'])
def upload_video():
    if 'video' not in request.files:
        return jsonify({'error': 'No video file provided'}), 400
    
    file = request.files['video']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'url': url_for('uploaded_file', filename=filename)
        })
    
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/analyze', methods=['POST'])
def analyze_video():
    if not FFMPEG_AVAILABLE:
        return jsonify({
            'error': 'FFmpeg is not installed or not found in PATH',
            'details': 'Please install FFmpeg to use video analysis features. Visit https://ffmpeg.org/download.html'
        }), 500
    
    data = request.json
    filename = data.get('filename')
    folder = data.get('folder', 'uploads')  # Default to uploads
    
    if not filename:
        return jsonify({'error': 'No filename provided'}), 400
    
    # Check both uploads and outputs folders
    if folder == 'outputs':
        video_path = os.path.join(app.config['OUTPUT_FOLDER'], filename)
    else:
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    # If not found, try the other folder
    if not os.path.exists(video_path):
        alternate_folder = app.config['OUTPUT_FOLDER'] if folder == 'uploads' else app.config['UPLOAD_FOLDER']
        video_path = os.path.join(alternate_folder, filename)
        
        if not os.path.exists(video_path):
            return jsonify({
                'error': 'Video file not found',
                'details': f'Tried: {filename} in both uploads and outputs folders'
            }), 404
    
    # Get video info
    info = get_video_info(video_path)
    if not info:
        return jsonify({'error': 'Could not analyze video'}), 500
    
    # Analyze scenes
    scenes = find_scenes(video_path)
    
    # Transcribe audio
    transcript = transcribe_audio(video_path)
    
    # Analyze content characteristics (using metadata, not vision API)
    print("Analyzing content characteristics...")
    try:
        visual_analysis = analyze_visual_content(video_path, info, scenes, transcript)
    except Exception as e:
        print(f"Content analysis failed: {e}")
        visual_analysis = "Content analysis not available at this time."
    
    # Create report
    duration = float(info['format']['duration'])
    width = info['streams'][0].get('width', 'Unknown')
    height = info['streams'][0].get('height', 'Unknown')
    
    report = f"""
    Video Analysis Report for "{filename}":
    
    TECHNICAL INFO:
    - Duration: {duration:.2f} seconds
    - Resolution: {width}x{height}
    - Scene Count: {len(scenes)} scenes detected.
    
    VISUAL CONTENT:
    {visual_analysis}
    
    AUDIO TRANSCRIPT:
    "{transcript[:300].strip()}..." 
    """
    
    # Get AI suggestions
    suggestions = get_ai_suggestions(report)
    
    return jsonify({
        'success': True,
        'analysis': {
            'duration': duration,
            'resolution': f"{width}x{height}",
            'scenes': len(scenes),
            'transcript': transcript[:500],
            'visual_content': visual_analysis
        },
        'suggestions': suggestions,
        'report': report
    })

@app.route('/analyze-workflow', methods=['POST'])
def analyze_workflow():
    """Analyze if a request is complex and break it down into steps."""
    data = request.json
    prompt = data.get('prompt')
    
    if not prompt:
        return jsonify({'error': 'No prompt provided'}), 400
    
    # Check if complex
    is_complex = analyze_complexity(prompt)
    
    if not is_complex:
        return jsonify({
            'is_complex': False,
            'message': 'This is a simple request and can be executed directly.'
        })
    
    # Break down into steps
    workflow = break_down_complex_request(prompt)
    
    if not workflow:
        return jsonify({'error': 'Could not create workflow'}), 500
    
    return jsonify({
        'is_complex': True,
        'workflow': workflow
    })

@app.route('/process', methods=['POST'])
def process_video():
    if not FFMPEG_AVAILABLE:
        return jsonify({
            'error': 'FFmpeg is not installed or not found in PATH',
            'details': 'Please install FFmpeg to process videos. Visit https://ffmpeg.org/download.html'
        }), 500
    
    data = request.json
    filename = data.get('filename')
    folder = data.get('folder', 'uploads')  # Default to uploads if not specified
    prompt = data.get('prompt')
    
    if not filename or not prompt:
        return jsonify({'error': 'Missing filename or prompt'}), 400
    
    # Determine the correct folder (uploads or outputs)
    if folder == 'outputs':
        video_path = os.path.join(app.config['OUTPUT_FOLDER'], filename)
    else:
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    if not os.path.exists(video_path):
        return jsonify({
            'error': 'Video file not found',
            'details': f'Looking for: {video_path}'
        }), 404
    
    # Load instructions and generate command
    instructions = load_instructions()
    command = generate_ffmpeg_command(prompt, instructions, video_path)
    
    if not command:
        return jsonify({'error': 'Could not generate command'}), 500
    
    # Clean up command (remove markdown formatting if present)
    command = command.replace('```bash', '').replace('```', '').strip()
    
    # Execute command
    try:
        # Extract output filename from command
        output_filename = None
        parts = command.split()
        for i, part in enumerate(parts):
            if part.endswith('.mp4') or part.endswith('.gif') or part.endswith('.avi'):
                if 'output' in part.lower():
                    output_filename = os.path.basename(part.strip('"'))
                    # Update command to use OUTPUT_FOLDER
                    new_output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
                    command = command.replace(part, f'"{new_output_path}"')
                    break
        
        if not output_filename:
            output_filename = f"output_{filename}"
            command += f' "{os.path.join(app.config["OUTPUT_FOLDER"], output_filename)}"'
        
        # Execute FFmpeg command with timeout (5 minutes max)
        print(f"Executing: {command}")
        result = subprocess.run(
            command, 
            shell=True, 
            check=True, 
            capture_output=True, 
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        return jsonify({
            'success': True,
            'command': command,
            'output_url': url_for('output_file', filename=output_filename),
            'output_filename': output_filename
        })
    
    except subprocess.TimeoutExpired:
        return jsonify({
            'error': 'Processing timed out (5 minute limit)',
            'suggestion': 'The video might be too large or complex. Try:\n1. Resize to 720p first\n2. Trim the video to a shorter length\n3. Use a smaller source video',
            'technical_details': 'FFmpeg processing exceeded 300 seconds'
        }), 500
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if e.stderr else str(e)
        
        # Provide user-friendly error messages
        if 'Not yet implemented' in error_msg:
            friendly_error = "The requested effect uses an unsupported FFmpeg feature. Try simpler commands like: 'speed up 2x', 'black and white', 'resize to 720p', or 'add fade effects'."
        elif 'Invalid' in error_msg or 'not found' in error_msg:
            friendly_error = "The generated command has invalid parameters. Try a simpler request."
        elif 'No such filter' in error_msg:
            friendly_error = "The requested filter is not available. Try basic operations like speed changes, color adjustments, or resizing."
        else:
            friendly_error = "FFmpeg encountered an error. Try a simpler editing request."
        
        return jsonify({
            'error': friendly_error,
            'technical_details': error_msg[:500],  # Limit error message length
            'suggestion': 'Try simpler commands like: "speed up the video", "make it black and white", "resize to 720p", or "add fade in and out"'
        }), 500
    except Exception as e:
        return jsonify({
            'error': 'An unexpected error occurred',
            'details': str(e)
        }), 500

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/outputs/<filename>')
def output_file(filename):
    return send_from_directory(app.config['OUTPUT_FOLDER'], filename)

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🎬 Aether Edit - AI Video Editor")
    print("="*60)
    
    if FFMPEG_AVAILABLE:
        print(f"✅ FFmpeg found: {FFMPEG_PATH}")
        print(f"✅ FFprobe found: {FFPROBE_PATH}")
    else:
        print("❌ FFmpeg NOT found - video processing will not work!")
        print("   Run 'install_ffmpeg.bat' to install FFmpeg")
    
    print("\n🌐 Starting web server at http://localhost:5000")
    print("="*60 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)

