import os
from pathlib import Path

# Thư mục gốc
BASE_DIR = Path(__file__).resolve().parent
ROOT_WORKSPACE = "user_workspaces"
PROFILE_DIR = os.path.join(os.getcwd(), "ChromeProfile_Gemini")

# FFmpeg setup (ĐÃ SỬA TÊN BIẾN THÀNH VIẾT HOA)
FFMPEG_BIN_PATH = BASE_DIR / "resourse4whisper" / "ffmpeg-8.0.1-essentials_build" / "bin"
FFMPEG_EXE = str(FFMPEG_BIN_PATH / "ffmpeg.exe")

# Prompt mặc định cho AI
DEFAULT_SYSTEM_PROMPT = """
### ROLE & OBJECTIVE
You are a Minimalist Motion Graphics Director... (Nội dung prompt của bạn)
"""