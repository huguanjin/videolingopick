import os
import glob
from core._1_ytdlp import find_video_files
import shutil
import time

def cleanup(history_dir="history", source_dir="output"):
    # Get video file name - 使用更稳健的方式获取视频名称
    try:
        video_file = find_video_files()
        video_name = video_file.split("/")[1]
        video_name = os.path.splitext(video_name)[0]
    except Exception as e:
        # 如果find_video_files失败，尝试从output目录中找到原始视频文件
        print(f"Warning: find_video_files failed: {e}")
        
        # 获取所有文件，排除生成的输出文件
        all_files = glob.glob(f"{source_dir}/*")
        original_video_files = []
        
        for f in all_files:
            if os.path.isfile(f):
                filename = os.path.basename(f)
                # 排除生成的文件
                if (not filename.startswith("output_") and 
                    not filename.endswith(('.srt', '.txt', '.log', '.wav', '.mp3')) and
                    filename not in ['中文配音.mp4', '英文原声.mp4', 'dub.mp3', 'normalized_dub.wav'] and
                    os.path.splitext(filename)[1][1:].lower() in ['mp4', 'webm', 'avi', 'mov', 'mkv']):
                    original_video_files.append(f)
        
        if original_video_files:
            video_file = original_video_files[0]
            video_name = os.path.splitext(os.path.basename(video_file))[0]
        else:
            # 如果找不到原始视频，使用时间戳作为备用方案
            import time
            video_name = f"video_{int(time.time())}"
            print(f"Warning: Using timestamp as video name: {video_name}")
    
    video_name = sanitize_filename(video_name, max_length=50)  # 限制目录名长度
    
    # Create required folders
    os.makedirs(history_dir, exist_ok=True)
    video_history_dir = os.path.join(history_dir, video_name)
    os.makedirs(video_history_dir, exist_ok=True)  # 确保主目录存在
    log_dir = os.path.join(video_history_dir, "log")
    gpt_log_dir = os.path.join(video_history_dir, "gpt_log")
    os.makedirs(log_dir, exist_ok=True)
    os.makedirs(gpt_log_dir, exist_ok=True)

    # 创建文件名映射记录
    filename_mapping = []
    
    # Move non-log files
    for file in glob.glob(f"{source_dir}/*"):
        if not file.endswith(('log', 'gpt_log')):
            original_name = os.path.basename(file)
            moved_name = move_file_with_mapping(file, video_history_dir, filename_mapping)

    # Move log files
    for file in glob.glob(f"{source_dir}/log/*"):
        original_name = os.path.basename(file)
        moved_name = move_file_with_mapping(file, log_dir, filename_mapping)

    # Move gpt_log files
    for file in glob.glob(f"{source_dir}/gpt_log/*"):
        original_name = os.path.basename(file)
        moved_name = move_file_with_mapping(file, gpt_log_dir, filename_mapping)
    
    # 保存文件名映射到txt文件
    if filename_mapping:
        mapping_file = os.path.join(video_history_dir, "original_filenames.txt")
        save_filename_mapping(mapping_file, filename_mapping)

    # Delete empty output directories
    try:
        os.rmdir(f"{source_dir}/log")
        os.rmdir(f"{source_dir}/gpt_log")
        os.rmdir(f"{source_dir}")
    except OSError:
        pass  # Ignore errors when deleting directories

def move_file(src, dst):
    # Get the source file name
    src_filename = os.path.basename(src)
    # 使用改进的文件名清理函数
    safe_filename = sanitize_filename(src_filename, max_length=60)  # 使用较短的长度
    dst_file = os.path.join(dst, safe_filename)
    
    # 再次检查完整路径长度
    full_dst_path = os.path.abspath(dst_file)
    if len(full_dst_path) > 240:  # 更保守的长度限制
        # 进一步缩短文件名
        name_part, ext_part = os.path.splitext(safe_filename)
        max_name_length = 30  # 非常保守的文件名长度
        if len(name_part) > max_name_length:
            name_part = name_part[:max_name_length]
        safe_filename = name_part + ext_part
        dst_file = os.path.join(dst, safe_filename)
    
    try:
        # 确保目标目录存在
        dst_dir = os.path.dirname(dst_file)
        os.makedirs(dst_dir, exist_ok=True)
        
        if os.path.exists(dst_file):
            if os.path.isdir(dst_file):
                # If destination is a folder, try to delete its contents
                shutil.rmtree(dst_file, ignore_errors=True)
            else:
                # If destination is a file, try to delete it
                os.remove(dst_file)
        
        shutil.move(src, dst_file, copy_function=shutil.copy2)
        print(f"Moved: {src} -> {dst_file}")
    except PermissionError:
        print(f"Permission error: Cannot delete {dst_file}, attempting to overwrite")
        try:
            # 确保目标目录存在
            dst_dir = os.path.dirname(dst_file)
            os.makedirs(dst_dir, exist_ok=True)
            
            shutil.copy2(src, dst_file)
            os.remove(src)
            print(f"Copied and deleted source file: {src} -> {dst_file}")
        except Exception as e:
            print(f"Move failed: {src} -> {dst_file}")
            print(f"Error message: {str(e)}")
    except Exception as e:
        print(f"Move failed: {src} -> {dst_file}")
        print(f"Error message: {str(e)}")

def sanitize_filename(filename, max_length=80):
    """改进的文件名清理函数，处理Windows路径长度限制"""
    import re
    
    # 替换全角冒号和其他特殊字符
    filename = filename.replace('：', '_')
    
    # Remove or replace disallowed characters (扩展列表包含更多问题字符)
    invalid_chars = '<>:"/\\|?*,+()[]{}^&%$#@!~`'
    for char in invalid_chars:
        filename = filename.replace(char, '_')
    
    # 移除控制字符和非打印字符
    filename = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', filename)
    
    # 清理连续的下划线和空格
    filename = re.sub(r'[_\s]+', '_', filename)
    
    # 对于中文文件名，只移除无法显示的字符，保留中文字符
    # 只有当文件名包含过多非ASCII字符时才进行转换
    try:
        # 尝试编码为系统默认编码
        filename.encode('gbk')
    except UnicodeEncodeError:
        # 如果无法编码为GBK，则转为ASCII安全的格式
        filename = filename.encode('ascii', 'ignore').decode('ascii')
    
    # 确保文件名不以点、空格或下划线结尾
    filename = filename.rstrip('._  ')
    
    # 限制文件名长度以避免路径过长，但不使用...符号
    if len(filename) > max_length:
        name_part, ext_part = os.path.splitext(filename)
        available_length = max_length - len(ext_part)
        if available_length > 0:
            # 截断时保留开头部分，不使用省略号
            filename = name_part[:available_length] + ext_part
        else:
            # 如果扩展名太长，只保留扩展名
            filename = filename[:max_length]
    
    # 确保文件名不为空
    if not filename.strip():
        filename = "unnamed_file"
    
    return filename

def move_file_with_mapping(src, dst_dir, mapping_list):
    """移动文件并记录文件名映射关系"""
    # Get the source file name
    src_filename = os.path.basename(src)
    # 使用改进的文件名清理函数
    safe_filename = sanitize_filename(src_filename, max_length=60)  # 使用较短的长度
    dst_file = os.path.join(dst_dir, safe_filename)
    
    # 再次检查完整路径长度
    full_dst_path = os.path.abspath(dst_file)
    if len(full_dst_path) > 240:  # 更保守的长度限制
        # 进一步缩短文件名
        name_part, ext_part = os.path.splitext(safe_filename)
        max_name_length = 30  # 非常保守的文件名长度
        if len(name_part) > max_name_length:
            name_part = name_part[:max_name_length]
        safe_filename = name_part + ext_part
        dst_file = os.path.join(dst_dir, safe_filename)
    
    # 记录文件名映射（如果文件名有变化）
    if src_filename != safe_filename:
        relative_dst = os.path.relpath(dst_file, dst_dir)
        mapping_list.append({
            'original': src_filename,
            'archived': safe_filename,
            'full_path': relative_dst
        })
    
    try:
        # 确保目标目录存在
        dst_dir_path = os.path.dirname(dst_file)
        os.makedirs(dst_dir_path, exist_ok=True)
        
        if os.path.exists(dst_file):
            if os.path.isdir(dst_file):
                # If destination is a folder, try to delete its contents
                shutil.rmtree(dst_file, ignore_errors=True)
            else:
                # If destination is a file, try to delete it
                os.remove(dst_file)
        
        shutil.move(src, dst_file, copy_function=shutil.copy2)
        print(f"Moved: {src} -> {dst_file}")
        return safe_filename
    except PermissionError:
        print(f"Permission error: Cannot delete {dst_file}, attempting to overwrite")
        try:
            # 确保目标目录存在
            dst_dir_path = os.path.dirname(dst_file)
            os.makedirs(dst_dir_path, exist_ok=True)
            
            shutil.copy2(src, dst_file)
            os.remove(src)
            print(f"Copied and deleted source file: {src} -> {dst_file}")
            return safe_filename
        except Exception as e:
            print(f"Move failed: {src} -> {dst_file}")
            print(f"Error message: {str(e)}")
            return None
    except Exception as e:
        print(f"Move failed: {src} -> {dst_file}")
        print(f"Error message: {str(e)}")
        return None

def save_filename_mapping(mapping_file, mapping_list):
    """保存文件名映射到txt文件，同时保留YouTube原始标题信息"""
    try:
        # 首先检查是否已存在YouTube原始标题映射
        youtube_title_info = None
        youtube_file_mappings = {}
        
        if os.path.exists(mapping_file):
            try:
                with open(mapping_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                # 提取YouTube原始标题信息
                if "YouTube下载文件名映射记录 - 真正的原始标题" in content:
                    lines = content.split('\n')
                    youtube_title = None
                    for i, line in enumerate(lines):
                        if line.startswith("真正的原始标题: "):
                            youtube_title = line.replace("真正的原始标题: ", "").strip()
                            break
                    
                    if youtube_title:
                        youtube_title_info = {
                            'title': youtube_title,
                            'timestamp': None
                        }
                        # 提取时间戳
                        for line in lines:
                            if line.startswith("下载时间: "):
                                youtube_title_info['timestamp'] = line.replace("下载时间: ", "").strip()
                                break
                    
                    # 提取文件映射关系
                    for line in lines:
                        if " -> 原始标题: " in line and line.startswith("下载文件: "):
                            parts = line.split(" -> 原始标题: ")
                            if len(parts) == 2:
                                file_name = parts[0].replace("下载文件: ", "").strip()
                                original_title = parts[1].strip()
                                youtube_file_mappings[file_name] = original_title
            except Exception as e:
                print(f"读取已存在映射文件时出错: {e}")
        
        # 写入新的映射文件
        with open(mapping_file, 'w', encoding='utf-8') as f:
            f.write("=== VideoLingo 完整文件名映射记录 ===\n")
            f.write(f"更新时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 60 + "\n\n")
            
            # 如果有YouTube原始标题信息，首先写入
            if youtube_title_info:
                f.write("📺 YouTube 视频原始标题信息\n")
                f.write("-" * 40 + "\n")
                f.write(f"真正的原始标题: {youtube_title_info['title']}\n")
                if youtube_title_info['timestamp']:
                    f.write(f"下载时间: {youtube_title_info['timestamp']}\n")
                f.write("\n")
                
                # 写入YouTube下载文件映射
                if youtube_file_mappings:
                    f.write("📋 YouTube 下载文件与原始标题映射:\n")
                    for file_name, original_title in youtube_file_mappings.items():
                        f.write(f"   {file_name} -> 原始标题: {original_title}\n")
                    f.write("\n")
            
            # 写入归档时的文件名截断映射
            if mapping_list:
                f.write("📁 归档时文件名截断映射\n")
                f.write("-" * 40 + "\n")
                f.write(f"共有 {len(mapping_list)} 个文件名被截断:\n\n")
                for i, mapping in enumerate(mapping_list, 1):
                    f.write(f"{i}. 原始文件名: {mapping['original']}\n")
                    f.write(f"   归档文件名: {mapping['archived']}\n")
                    f.write(f"   相对路径: {mapping['full_path']}\n")
                    f.write("-" * 40 + "\n")
            else:
                f.write("📁 归档时文件名截断映射\n")
                f.write("-" * 40 + "\n")
                f.write("所有文件名未被截断，无需映射记录。\n")
            
            # 添加说明信息
            f.write("\n💡 说明:\n")
            f.write("- YouTube原始标题: 从YouTube API获取的真实视频标题\n")
            f.write("- 归档截断映射: 由于Windows路径长度限制而被截断的文件名\n")
        
        print(f"文件名映射已保存到: {mapping_file}")
    except Exception as e:
        print(f"保存文件名映射失败: {e}")

if __name__ == "__main__":
    cleanup()