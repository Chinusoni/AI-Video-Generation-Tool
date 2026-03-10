import os
import requests
import numpy as np
import textwrap
from django.conf import settings
from google import genai
from moviepy.editor import VideoFileClip, ImageClip, CompositeVideoClip, AudioFileClip
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont

# --- THE FIX FOR PYTHON 3.13 & MOVIEPY ---
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.Resampling.LANCZOS
# -----------------------------------------

NEWS_API_KEY = "004cf952742446ec84e6e87a8dca73ec"
GEMINI_API_KEY = "AIzaSyB2-eRSVcnlbjkzk05IhpnLSslQhYvTVTQ"
PEXELS_API_KEY = "6B8dMdIh1Mljvavs9zbeo5rEYWUvk2PufXaxjEQPAPxBq3EiZlKifF0d"


def make_text_clip(text, video_width=1080, fontsize=40, padding=20):
    """
    Creates a MoviePy ImageClip with wrapped text using Pillow.
    Supports Hindi (Devanagari) and English. No ImageMagick required.
    """
    max_chars = int(video_width / (fontsize * 0.6))
    wrapped = textwrap.fill(text, width=max_chars)
    lines = wrapped.split('\n')

    # Hindi needs a Devanagari font — fall back gracefully if not found
    font = None
    hindi_font_paths = [
        "C:/Windows/Fonts/Nirmala.ttf",          # Windows built-in Hindi font
        "C:/Windows/Fonts/NirmalaB.ttf",
        "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",  # Linux
        "NotoSansDevanagari-Regular.ttf",         # if placed in project root
    ]
    for path in hindi_font_paths:
        try:
            font = ImageFont.truetype(path, fontsize)
            break
        except IOError:
            continue
    if font is None:
        font = ImageFont.load_default()

    dummy_img = Image.new("RGBA", (1, 1))
    draw = ImageDraw.Draw(dummy_img)
    line_heights = [draw.textbbox((0, 0), line, font=font)[3] for line in lines]
    line_widths  = [draw.textbbox((0, 0), line, font=font)[2] for line in lines]

    total_height = sum(line_heights) + padding * (len(lines) + 1)
    total_width  = min(max(line_widths) + padding * 2, video_width)

    img = Image.new("RGBA", (total_width, total_height), (0, 0, 0, 180))
    draw = ImageDraw.Draw(img)

    y = padding
    for line, lh in zip(lines, line_heights):
        lw = draw.textbbox((0, 0), line, font=font)[2]
        x = (total_width - lw) // 2
        draw.text((x, y), line, font=font, fill=(255, 255, 255, 255))
        y += lh + padding // 2

    return np.array(img.convert("RGBA"))


def fetch_delhi_hindi_news():
    """
    Fetches top news from Delhi/India using NewsAPI.
    Returns (title, raw_script_in_english) — Gemini will translate to Hindi.
    """
    # NewsAPI supports 'in' country code for India
    url = (
        f"https://newsapi.org/v2/top-headlines"
        f"?country=in"
        f"&q=Delhi"
        f"&language=en"          # fetch in English, Gemini will translate
        f"&pageSize=1"
        f"&apiKey={NEWS_API_KEY}"
    )
    data = requests.get(url).json()

    articles = data.get("articles", [])
    if not articles:
        # Fallback if no Delhi-specific article found
        url_fallback = (
            f"https://newsapi.org/v2/top-headlines"
            f"?country=in&pageSize=1&apiKey={NEWS_API_KEY}"
        )
        data = requests.get(url_fallback).json()
        articles = data.get("articles", [])

    title = articles[0]["title"] if articles else "दिल्ली में आज कोई बड़ी खबर नहीं मिली।"
    return title


def generate_hindi_script(title):
    """
    Uses Gemini to translate + summarize the news title into Hindi (3 sentences).
    """
    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=(
                f"नीचे दी गई खबर को हिंदी में 3 छोटे और सरल वाक्यों में summarize करो। "
                f"केवल हिंदी में लिखो, कोई अंग्रेजी नहीं:\n\n{title}"
            )
        )
        return response.text.strip()
    except Exception as e:
        print(f"Gemini error: {e}")
        return f"आज दिल्ली में बड़ी खबर: {title}। यह एक महत्वपूर्ण घटना है। अधिक जानकारी के लिए जुड़े रहें।"


def get_pexels_video(query="delhi india city"):
    """
    Fetches a relevant background video from Pexels.
    Uses 'delhi india city' for Hindi news, 'news' for English news.
    """
    headers = {"Authorization": PEXELS_API_KEY}
    url = f"https://api.pexels.com/videos/search?query={query}&per_page=1&orientation=portrait"
    data = requests.get(url, headers=headers).json()
    return data["videos"][0]["video_files"][0]["link"]


def download_video(url, save_path):
    response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
    with open(save_path, 'wb') as f:
        f.write(response.content)


def assemble_video(bg_video_path, script, audio_lang, output_path):
    """
    Core assembly function — works for both English and Hindi.
    audio_lang: 'en' for English, 'hi' for Hindi
    """
    # TTS Audio
    audio_path = os.path.join(settings.MEDIA_ROOT, f"temp_audio_{audio_lang}.mp3")
    tts = gTTS(text=script, lang=audio_lang, slow=False)
    tts.save(audio_path)
    audio = AudioFileClip(audio_path)

    # Background Video
    bg_clip = (
        VideoFileClip(bg_video_path)
        .subclip(0, audio.duration)
        .resize(height=1920, width=1080)
    )

    # Text Overlay
    # Use larger font for Hindi so Devanagari characters render clearly
    font_size = 45 if audio_lang == 'hi' else 40
    text_array = make_text_clip(script, video_width=1080, fontsize=font_size)
    txt_clip = (
        ImageClip(text_array, ismask=False)
        .set_duration(audio.duration)
        .set_position(("center", "center"))
    )

    # Composite & Export
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    final_video = CompositeVideoClip([bg_clip, txt_clip]).set_audio(audio)
    final_video.write_videofile(output_path, fps=24, codec="libx264")


# ─────────────────────────────────────────────
#  PUBLIC PIPELINE FUNCTIONS
# ─────────────────────────────────────────────

def generate_video_pipeline():
    """Original pipeline — English news, global."""
    news_url = f"https://newsapi.org/v2/top-headlines?country=us&apiKey={NEWS_API_KEY}"
    news_data = requests.get(news_url).json()
    title = news_data["articles"][0]["title"]

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=f"Summarize this into 3 short sentences for a video: {title}"
        )
        script = response.text.strip()
    except Exception as e:
        print(f"Gemini error: {e}")
        script = f"Breaking news: {title}. This is a major story. Stay tuned for more updates."

    video_url = get_pexels_video(query="news broadcast")
    temp_video_path = os.path.join(settings.MEDIA_ROOT, "temp_bg_en.mp4")
    download_video(video_url, temp_video_path)

    final_name = f"video_en_{os.urandom(4).hex()}.mp4"
    final_path = os.path.join(settings.MEDIA_ROOT, 'videos', final_name)
    assemble_video(temp_video_path, script, audio_lang='en', output_path=final_path)

    return title, script, f"videos/{final_name}"


def generate_delhi_hindi_video_pipeline():
    """NEW pipeline — Delhi/India news summarized and spoken in Hindi."""
    # 1. Fetch Delhi news
    title = fetch_delhi_hindi_news()

    # 2. Gemini → Hindi script
    script = generate_hindi_script(title)

    # 3. Delhi/India background video
    video_url = get_pexels_video(query="delhi india city street")
    temp_video_path = os.path.join(settings.MEDIA_ROOT, "temp_bg_hi.mp4")
    download_video(video_url, temp_video_path)

    # 4. Assemble in Hindi
    final_name = f"video_hi_{os.urandom(4).hex()}.mp4"
    final_path = os.path.join(settings.MEDIA_ROOT, 'videos', final_name)
    assemble_video(temp_video_path, script, audio_lang='hi', output_path=final_path)

    return title, script, f"videos/{final_name}"