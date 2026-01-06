import os
import time
import torch
from config import *
from utils.system_utils import setup_environment, get_user_workspace
from core.transcriber import WhisperTranscriber, load_whisper_model
from core.ai_processor import run_gemini_automation
from core.excel_exporter import txt_to_excel

def main(audio_file_path, tester_name="Default_User"):
    # 1. Khởi tạo môi trường & Thư mục data
    setup_environment()
    if not os.path.exists("data"):
        os.makedirs("data")
    
    # Tạo workspace riêng cho mỗi lần chạy trong thư mục data
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    workspace = os.path.join("data", f"{tester_name}_{timestamp}")
    os.makedirs(workspace, exist_ok=True)
    
    print(f"🚀 Bắt đầu xử lý: {audio_file_path}")
    print(f"📂 Kết quả sẽ lưu tại: {workspace}")

    # 2. Load Model Whisper (Tận dụng hàm cũ)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = load_whisper_model("medium", device, "float16")

    # 3. Transcribe (Tận dụng Class cũ)
    transcriber = WhisperTranscriber("medium", device, "float16")
    success, duration, word_srt, final_srt = transcriber.transcribe_process(
        model, 
        audio_file_path, 
        status_container=None # Bỏ qua vì không dùng Streamlit
    )

    if not success:
        print("❌ Lỗi trong quá trình Transcribe.")
        return

    # Di chuyển file SRT vào workspace
    target_srt = os.path.join(workspace, os.path.basename(final_srt))
    os.rename(final_srt, target_srt)

    # 4. Xử lý AI (Gemini Automation)
    output_txt = os.path.join(workspace, "ai_result.txt")
    print("🤖 Đang gửi dữ liệu sang Gemini...")
    
    # Chú ý: Gemini Automation yêu cầu bạn đã chạy OpenProfile.py trước đó
    ai_success = run_gemini_automation(
        target_srt, 
        output_txt, 
        chunk_size=10, 
        gemini_url="https://gemini.google.com", 
        status_callback=print # Log trực tiếp ra console
    )

    if ai_success:
        # 5. Xuất Excel
        output_excel = os.path.join(workspace, "final_data.xlsx")
        print("📊 Đang tạo file Excel...")
        if txt_to_excel(output_txt, output_excel):
            print(f"✅ Hoàn thành! File: {output_excel}")
        else:
            print("⚠️ AI chạy xong nhưng format text không hợp lệ để tạo Excel.")
    else:
        print("❌ Lỗi xử lý AI.")

if __name__ == "__main__":
    # Nhập đường dẫn file audio của bạn ở đây
    PATH_TO_AUDIO = "duong/dan/den/file/audio.mp3" 
    main(PATH_TO_AUDIO, tester_name="Production_Test")