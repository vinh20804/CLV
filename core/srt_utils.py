import os
import re
from datetime import datetime

def get_duration_in_seconds(time_range_str):
    try:
        start_str, end_str = time_range_str.split(' --> ')
        start_str, end_str = start_str.replace(',', '.'), end_str.replace(',', '.')
        time_format = "%H:%M:%S.%f"
        t_start = datetime.strptime(start_str, time_format)
        t_end = datetime.strptime(end_str, time_format)
        return (t_end - t_start).total_seconds()
    except: return 0.0

def parse_srt_data(text_content):
    indices, timestamps, contents = [], [], []
    blocks = text_content.strip().split('\n\n')
    for block in blocks:
        lines = block.split('\n')
        if len(lines) >= 3:
            indices.append(lines[0].strip())
            timestamps.append(lines[1].strip())
            contents.append(" ".join([line.strip() for line in lines[2:]]))
    return indices, timestamps, contents


def save_to_srt(filename, ids, times, texts):
    with open(filename, "w", encoding='utf-8') as out:
        for i in range(len(ids)):
            out.write(str(i + 1) + '\n')
            out.write(f"{times[i]}\n") 
            out.write(texts[i] + '\n')
            out.write('\n')
    return filename

def merge_blocks_by_sentence(ids, times, texts, max_time=15.0):
    new_ids, new_times, new_texts = [], [], []
    buf_text = []
    buf_dur = 0
    buf_start = None
    buf_end = None
    buf_id = None

    for i in range(len(ids)):
        curr_text = texts[i]
        curr_time = times[i]
        curr_dur = get_duration_in_seconds(curr_time)
        try:
            curr_start, curr_end = curr_time.split(' --> ')
        except: continue

        if not buf_text:
            buf_id = ids[i]
            buf_start = curr_start

        buf_text.append(curr_text)
        buf_dur += curr_dur
        buf_end = curr_end 

        ends_with_dot = curr_text.strip().endswith(('.', '?', '!'))
        is_too_long = buf_dur >= max_time

        if ends_with_dot or is_too_long:
            new_ids.append(buf_id)
            new_times.append(f"{buf_start} --> {buf_end}")
            new_texts.append(" ".join(buf_text))
            
            buf_text = []
            buf_dur = 0
            buf_start = None

    if buf_text:
        new_ids.append(buf_id)
        new_times.append(f"{buf_start} --> {buf_end}")
        new_texts.append(" ".join(buf_text))

    return new_ids, new_times, new_texts

def merge_blocks_by_duration(ids, times, texts, max_time=11.0):
    final_ids, final_times, final_texts = [], [], []
    durations = [get_duration_in_seconds(t) for t in times]

    buf_text = []
    buf_dur = 0
    buf_start = None
    buf_end = None
    buf_id = None

    for i in range(len(ids)):
        curr_id = ids[i]
        curr_dur = durations[i]
        curr_text = texts[i]
        try:
            curr_start, curr_end = times[i].split(' --> ')
        except: continue

        if (buf_dur + curr_dur > max_time) and (len(buf_text) > 0):
            final_ids.append(buf_id)
            final_times.append(f"{buf_start} --> {buf_end}")
            final_texts.append(" ".join(buf_text))

            buf_id = curr_id
            buf_dur = curr_dur
            buf_text = [curr_text]
            buf_start = curr_start
            buf_end = curr_end
        else:
            if buf_id is None:
                buf_id = curr_id
                buf_start = curr_start
            
            buf_dur += curr_dur
            buf_text.append(curr_text)
            buf_end = curr_end

    if buf_text:
        final_ids.append(buf_id)
        final_times.append(f"{buf_start} --> {buf_end}")
        final_texts.append(" ".join(buf_text))

    return final_ids, final_times, final_texts


def split_srt_blocks(file_path):
    if not os.path.exists(file_path): return []
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    return content.split('\n\n')