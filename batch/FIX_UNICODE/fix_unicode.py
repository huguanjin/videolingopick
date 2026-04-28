# fix_unicode.py
import json
import os

def fix_unicode_in_files():
    """修复文件中的Unicode转义问题"""
    files_to_fix = [
        './trans_src.srt'
    ]
    
    for file_path in files_to_fix:
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 解码Unicode转义序列
            if '\\u' in content:
                try:
                    # 对于JSON文件
                    if file_path.endswith('.json'):
                        data = json.loads(content)
                        with open(file_path, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)
                    # 对于SRT文件
                    else:
                        decoded_content = content.encode().decode('unicode_escape')
                        with open(file_path, 'w', encoding='utf-8') as f:
                            f.write(decoded_content)
                    
                    print(f"✅ 已修复: {file_path}")
                except Exception as e:
                    print(f"❌ 修复失败 {file_path}: {e}")

if __name__ == "__main__":
    fix_unicode_in_files()