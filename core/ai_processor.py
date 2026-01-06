import traceback
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from openai import OpenAI
import pyperclip
import time
import re
import os  # <--- Quan trọng: Import os ở đây để dùng toàn cục
import random
from config import PROFILE_DIR
from utils.srt_utils import split_srt_blocks
from utils.system_utils import update_live_preview

def wait_for_gemini_finish(driver, timeout=120):
    wait = WebDriverWait(driver, timeout)
    try:
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[aria-label*='Send'], button[aria-label*='Gửi']")))
        time.sleep(2) 
        return True
    except Exception:
        return False

def count_valid_json_lines(text_content):
    if not text_content: return 0
    return len([l for l in text_content.strip().split('\n') if re.search(r'(\{.*\})', l)])
    
def run_gemini_automation(input_srt_path, output_txt_path, chunk_size, gemini_url, status_callback, preview_placeholder=None):
    # Kiểm tra và tạo thư mục profile nếu chưa có
    if not os.path.exists(PROFILE_DIR): os.makedirs(PROFILE_DIR)
    
    options = uc.ChromeOptions()
    options.add_argument(f'--user-data-dir={PROFILE_DIR}')
    options.add_argument('--profile-directory=Default')
    options.add_argument('--no-first-run')
    options.add_argument('--password-store=basic')

    status_callback("🚀 Đang khởi động trình duyệt (Gemini Mode)...")
    driver = None
    try:
        driver = uc.Chrome(options=options)
        driver.set_window_size(800, 800)
        
        status_callback(f"🔗 Truy cập: {gemini_url}")
        driver.get(gemini_url)
        wait = WebDriverWait(driver, 30)

        # Logic login check
        try:
            status_callback("🔐 Kiểm tra đăng nhập...")
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='textbox']")))
        except:
            status_callback("⚠️ Chưa đăng nhập! Vui lòng đăng nhập trong 45s.")
            time.sleep(45)
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='textbox']")))

        blocks = split_srt_blocks(input_srt_path)
        chunks = [blocks[i:i + chunk_size] for i in range(0, len(blocks), chunk_size)]
        status_callback(f"📄 Tổng {len(blocks)} blocks. Chia thành {len(chunks)} chunks.")

        if os.path.exists(output_txt_path): os.remove(output_txt_path)

        with open(output_txt_path, "a", encoding="utf-8") as f_out:
            for index, chunk in enumerate(chunks):
                expected_count = len(chunk)
                status_callback(f"📤 Gửi Chunk {index + 1}/{len(chunks)}...")
                
                prompt_text = "\n\n".join(chunk)
                pyperclip.copy(prompt_text)
                
                prompt_box = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='textbox']")))
                prompt_box.click()
                time.sleep(1)
                prompt_box.send_keys(Keys.CONTROL, 'v')
                time.sleep(1)
                prompt_box.send_keys(Keys.ENTER)
                
                accumulated_text = ""
                max_retries = 15
                retry_count = 0
                
                while retry_count < max_retries:
                    status_callback(f"⏳ Đợi phản hồi Chunk {index + 1} (Lần {retry_count})...")
                    
                    if wait_for_gemini_finish(driver):
                        responses = driver.find_elements(By.CSS_SELECTOR, ".model-response-text")
                        if responses:
                            latest_response = responses[-1].text
                            if retry_count == 0: accumulated_text = latest_response
                            else: accumulated_text += "\n" + latest_response

                            current_valid = count_valid_json_lines(accumulated_text)
                            status_callback(f"📊 Chunk {index + 1}: Nhận {current_valid}/{expected_count} JSON lines.")

                            if current_valid >= expected_count:
                                f_out.write(accumulated_text + "\n\n")
                                f_out.flush() 
                                
                                # === CẬP NHẬT PREVIEW ===
                                if preview_placeholder:
                                    update_live_preview(output_txt_path, preview_placeholder)
                                # ========================
                                
                                break
                            else:
                                retry_count += 1
                                if retry_count < max_retries:
                                    prompt_box = driver.find_element(By.CSS_SELECTOR, "div[role='textbox']")
                                    prompt_box.send_keys("Vẫn chưa đủ số lượng dòng JSON. Hãy tiếp tục output các dòng còn thiếu. Chỉ output định dạng JSON.")
                                    prompt_box.send_keys(Keys.ENTER)
                                    time.sleep(3)
                                else:
                                    f_out.write(accumulated_text + "\n\n")
                                    f_out.flush()
                                    if preview_placeholder:
                                        update_live_preview(output_txt_path, preview_placeholder)
                        else: break
                    else: break
                time.sleep(random.uniform(2, 4))

        status_callback("🎉 Hoàn tất Automation!")
        time.sleep(5)
        return True
    except Exception as e:
        status_callback(f"❌ Lỗi: {str(e)}")
        
        # --- IN CHI TIẾT LỖI RA TERMINAL ---
        print("\n" + "="*30)
        print("🔴 DEBUG CHI TIẾT LỖI:")
        traceback.print_exc()  # <--- Lệnh này sẽ in dòng gây lỗi cụ thể
        print("="*30 + "\n")
        # -----------------------------------
        
        return False
    finally:
        if driver: driver.quit()

def run_lm_studio_api(input_srt_path, output_txt_path, chunk_size, api_base, api_key, model_name, system_prompt, status_callback, preview_placeholder=None):
    try:
        client = OpenAI(base_url=api_base, api_key=api_key)
        
        status_callback(f"🔗 Đang kết nối tới API: {api_base}...")
        try:
            client.models.list()
        except Exception as e:
            status_callback(f"❌ Không thể kết nối tới LM Studio. Lỗi: {e}")
            return False

        blocks = split_srt_blocks(input_srt_path)
        chunks = [blocks[i:i + chunk_size] for i in range(0, len(blocks), chunk_size)]
        status_callback(f"📄 Tổng {len(blocks)} blocks. Chia thành {len(chunks)} chunks.")

        if os.path.exists(output_txt_path): os.remove(output_txt_path)

        with open(output_txt_path, "a", encoding="utf-8") as f_out:
            for index, chunk in enumerate(chunks):
                user_content = "\n\n".join(chunk)
                status_callback(f"📤 Đang gửi Chunk {index + 1}/{len(chunks)} qua API...")

                try:
                    response = client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_content}
                        ],
                        temperature=0.7,
                        max_tokens=-1, 
                        stream=False
                    )
                    
                    if not response or not hasattr(response, 'choices') or not response.choices:
                         raise ValueError(f"API trả về lỗi cấu trúc: {response}")

                    content = response.choices[0].message.content
                    if not content: raise ValueError("Empty Content")

                    valid_lines = count_valid_json_lines(content)
                    status_callback(f"✅ Chunk {index + 1} xong. Nhận được {valid_lines} dòng JSON.")
                    
                    f_out.write(content + "\n\n")
                    f_out.flush() 

                    if preview_placeholder:
                        update_live_preview(output_txt_path, preview_placeholder)
                    
                except Exception as e:
                    error_msg = str(e)
                    status_callback(f"❌ Lỗi API ở Chunk {index + 1}: {error_msg}")
                    f_out.write(f"\n[ERROR CHUNK {index+1}]: {error_msg}\n\n")

        status_callback("🎉 Hoàn tất xử lý qua API!")
        return True

    except Exception as e:
        status_callback(f"❌ Lỗi khởi tạo Client: {str(e)}")
        return False