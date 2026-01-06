import whisperx
import gc
import torch
import time
import os
from utils.system_utils import suppress_output, format_timestamp
from utils.srt_utils import parse_srt_data, merge_blocks_by_sentence, merge_blocks_by_duration, save_to_srt
import streamlit as st

@st.cache_resource(show_spinner=False)
def load_whisper_model(model_size, device, compute_type):
    with suppress_output():
        return whisperx.load_model(model_size, device, compute_type=compute_type)


class WhisperTranscriber:
    def __init__(self, model_size, device, compute_type, batch_size=16):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.batch_size = batch_size

    def transcribe_process(self, model, audio_path: str, language=None, status_container=None, max_merge_time=11.0):
        if not os.path.exists(audio_path): return False, 0, None, None
        start_time = time.time()
        audio = whisperx.load_audio(audio_path)
        
        if status_container: status_container.write("🎧 Đang Transcribe...")
        result = model.transcribe(audio, batch_size=self.batch_size, language=language)

        if status_container: status_container.write("⏳ Đang Align...")
        try:
            model_a, metadata = whisperx.load_align_model(language_code=result["language"], device=self.device)
            result = whisperx.align(result["segments"], model_a, metadata, audio, self.device, return_char_alignments=False)
            del model_a; del metadata; gc.collect(); torch.cuda.empty_cache()
        except Exception as e:
            if status_container: status_container.warning(f"⚠️ Align lỗi: {e}")

        if status_container: status_container.write("💾 Đang xử lý và lưu các phiên bản SRT...")
        word_srt_path = self._save_srt(result["segments"], audio_path, is_word_level=True)
        raw_srt_path = self._save_srt(result["segments"], audio_path, is_word_level=False, suffix=".raw.srt")
        
        if status_container: status_container.write("🔄 Đang chạy thuật toán tối ưu sub (Step 1 & 2)...")
        try:
            with open(raw_srt_path, "r", encoding='utf-8') as f:
                raw_content = f.read()
            ids_raw, times_raw, texts_raw = parse_srt_data(raw_content)
            ids_s1, times_s1, texts_s1 = merge_blocks_by_sentence(ids_raw, times_raw, texts_raw, max_time=max_merge_time)
            ids_final, times_final, texts_final = merge_blocks_by_duration(ids_s1, times_s1, texts_s1, max_time=max_merge_time)
            
            base_final_name = raw_srt_path.replace(".raw.srt", "_Final_Merged.srt")
            final_srt_path = save_to_srt(base_final_name, ids_final, times_final, texts_final)
            
        except Exception as e:
            if status_container: status_container.error(f"⚠️ Lỗi thuật toán merge: {e}. Dùng bản gốc.")
            final_srt_path = raw_srt_path

        duration = time.time() - start_time
        return True, duration, word_srt_path, final_srt_path

    def _save_srt(self, segments, audio_path, is_word_level=False, suffix=None):
        if suffix is None:
            suffix = "_word.srt" if is_word_level else ".srt"
        base_name = os.path.splitext(os.path.basename(audio_path))[0]
        output_file = os.path.join(os.path.dirname(audio_path), f"{self.model_size}_{base_name}{suffix}")
        
        with open(output_file, "w", encoding="utf-8") as f:
            counter = 1
            if is_word_level:
                for seg in segments:
                    if 'words' not in seg: continue
                    for w in seg['words']:
                        if 'start' in w and 'end' in w:
                            f.write(f"{counter}\n{format_timestamp(w['start'])} --> {format_timestamp(w['end'])}\n{w['word'].strip()}\n\n")
                            counter += 1
            else:
                for seg in segments:
                    if 'start' in seg and 'end' in seg:
                        f.write(f"{counter}\n{format_timestamp(seg['start'])} --> {format_timestamp(seg['end'])}\n{seg['text'].strip()}\n\n")
                        counter += 1
        return output_file