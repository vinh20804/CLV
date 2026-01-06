import pandas as pd
import re
import os

def txt_to_excel(input_file, output_file):
    if not os.path.exists(input_file): 
        print(f"❌ File không tồn tại: {input_file}")
        return False
        
    data_list = []
    
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        for index, line in enumerate(lines):
            line = line.strip()
            if not line: continue

            # Regex tìm chuỗi bắt đầu bằng '{' và kết thúc bằng '}'
            match = re.search(r'(\{.*\})', line)
            
            if match:
                json_content = match.group(1)
                prefix_content = line[:match.start()].strip() 
                
                data_list.append({
                    "Line ID": index + 1,
                    "Raw Timestamp/Text": prefix_content,
                    "Data JSON": json_content
                })

        if data_list:
            df = pd.DataFrame(data_list)
            df.to_excel(output_file, index=False, engine='openpyxl')
            return True
        else:
            return False

    except Exception as e:
        print(f"❌ Có lỗi xảy ra: {str(e)}")
        return False