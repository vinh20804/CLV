import os
import re
import torch
import logging
import contextlib
import sys
from pathlib import Path
# Gọi đúng tên biến đã khai báo trong config.py
from config import ROOT_WORKSPACE, FFMPEG_BIN_PATH
from config import FFMPEG_EXE

def setup_environment():
    """Thiết lập các biến môi trường và cấu hình Torch"""
    os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3" 
    os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "0"
    # Thêm FFmpeg vào PATH hệ thống
    os.environ["PATH"] = str(FFMPEG_BIN_PATH) + os.pathsep + os.environ["PATH"]
    
    # Sửa lỗi Torch load weights
    _original_torch_load = torch.load
    def new_torch_load(*args, **kwargs):
        kwargs['weights_only'] = False 
        return _original_torch_load(*args, **kwargs)
    torch.load = new_torch_load

def get_user_workspace(username):
    """Tạo và trả về đường dẫn thư mục làm việc của user"""
    safe_name = re.sub(r'[\\/*?:"<>|]', "", username).strip().replace(" ", "_") or "default_user"
    user_path = os.path.join(ROOT_WORKSPACE, safe_name)
    os.makedirs(user_path, exist_ok=True)
    return user_path

def format_timestamp(seconds: float) -> str:
    """Chuyển đổi giây sang định dạng SRT timestamp (00:00:00,000)"""
    x = int(seconds)
    msec = int((seconds - x) * 1000)
    hours, minutes, seconds = x // 3600, (x % 3600) // 60, x % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{msec:03d}"

@contextlib.contextmanager
def suppress_output():
    """Phiên bản an toàn hơn để chặn log mà không làm đóng file stream"""
    # Lưu lại mức log cũ
    old_level = logging.getLogger().level
    # Chặn đứng các log từ level WARNING trở xuống
    logging.getLogger().setLevel(logging.ERROR)
    
    # Chặn stdout tạm thời nhưng không đóng file
    null_f = open(os.devnull, 'w')
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    try:
        sys.stdout = null_f
        sys.stderr = null_f
        yield
    finally:
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        null_f.close()
        logging.getLogger().setLevel(old_level)

def write_log_user(user_path, file_name, size_mb, duration, model_size, compute_type):
    """Ghi log lịch sử xử lý của người dùng"""
    import time
    log_file = os.path.join(user_path, "user_log.txt")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"File: {file_name} | Size: {size_mb:.2f} MB | Time: {duration:.2f}s | Model: {model_size} | Type: {compute_type} [{time.strftime('%Y-%m-%d %H:%M:%S')}] \n")

def check_ffmpeg():
    return os.path.exists(FFMPEG_EXE)

def save_uploaded_file(uploaded_file, user_path):
    """Lưu file từ Streamlit upload vào thư mục workspace của user"""
    try:
        file_path = os.path.join(user_path, uploaded_file.name)
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        return file_path
    except Exception as e:
        print(f"Lỗi lưu file: {e}")
        return None


def update_live_preview(txt_file_path, placeholder):
    """
    Chỉ hiện nội dung file TXT thô.
    """
    if not os.path.exists(txt_file_path):
        placeholder.warning("⏳ Đang đợi file được tạo...")
        return

    try:
        # Mở file chỉ để đọc
        with open(txt_file_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        if not content.strip():
            placeholder.info("📭 File đã có nhưng chưa có chữ nào (AI đang suy nghĩ...)")
            return

        # HIỆN NGUYÊN VĂN NỘI DUNG FILE
        # Lấy 3000 ký tự cuối cùng để không bị dài quá
        display_content = content[-3000:] if len(content) > 3000 else content
        
        placeholder.markdown(f"**📄 Dữ liệu thô đang ghi (Last 3000 chars):**")
        placeholder.code(display_content, language="json")

    except Exception as e:
        placeholder.error(f"Không đọc được file: {e}")
