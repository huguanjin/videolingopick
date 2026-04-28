import os
import sys
import gc
import re

# 添加项目根目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
sys.path.insert(0, project_root)

from batch.utils.settings_check import check_settings
from batch.utils.video_processor import process_video
from core.config_utils import load_key, update_key
import pandas as pd
from rich.console import Console
from rich.panel import Panel
import time
import shutil

console = Console()

def clean_status_message(message):
    """清理状态消息中的emoji和不兼容字符，确保可以保存到Excel"""
    if not isinstance(message, str):
        return str(message)
    
    # 移除emoji和其他不兼容字符
    # 保留基本的ASCII字符、中文、常见标点
    cleaned = re.sub(r'[^\x00-\x7F\u4e00-\u9fff\u3400-\u4dbf\uff00-\uffef\s\-_.:()[\]{}]', '', message)
    
    # 清理多余的空格和特殊字符
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    # 限制长度避免Excel单元格过长
    if len(cleaned) > 500:
        cleaned = cleaned[:497] + "..."
    
    return cleaned

def record_and_update_config(source_language, target_language):
    original_source_lang = load_key('whisper.language')
    original_target_lang = load_key('target_language')
    
    if source_language and not pd.isna(source_language):
        update_key('whisper.language', source_language)
    if target_language and not pd.isna(target_language):
        update_key('target_language', target_language)
    
    return original_source_lang, original_target_lang

def record_and_update_watermark_config(row):
    """处理水印配置并返回原始值用于恢复"""
    from core.config_utils import load_key as config_load_key, save_key as config_save_key
    
    original_values = {}
    
    # 保存原始配置
    original_values['enabled'] = config_load_key('watermark.enabled', False)
    original_values['text'] = config_load_key('watermark.text', '')
    original_values['position'] = config_load_key('watermark.position', 'topleft')
    original_values['fontsize'] = config_load_key('watermark.fontsize', 24)
    original_values['color'] = config_load_key('watermark.font_color', 'FFFFFF')
    original_values['opacity'] = config_load_key('watermark.opacity', 0.7)
    
    # 检查是否有水印列（向后兼容）
    if 'Watermark Enabled' in row:
        # 处理启用状态
        if not pd.isna(row['Watermark Enabled']):
            enabled = bool(int(row['Watermark Enabled']))
            config_save_key('watermark.enabled', enabled)
        
        # 处理自定义水印配置（如果有的话）
        if not pd.isna(row.get('Watermark Text', '')):
            config_save_key('watermark.text', str(row['Watermark Text']))
        if not pd.isna(row.get('Watermark Position', '')):
            config_save_key('watermark.position', str(row['Watermark Position']))
        if not pd.isna(row.get('Watermark FontSize', '')):
            config_save_key('watermark.fontsize', int(row['Watermark FontSize']))
        if not pd.isna(row.get('Watermark Color', '')):
            config_save_key('watermark.font_color', str(row['Watermark Color']))
        if not pd.isna(row.get('Watermark Opacity', '')):
            config_save_key('watermark.opacity', float(row['Watermark Opacity']))
    
    return original_values

def restore_watermark_config(original_values):
    """恢复原始水印配置"""
    from core.config_utils import save_key as config_save_key
    
    config_save_key('watermark.enabled', original_values['enabled'])
    config_save_key('watermark.text', original_values['text'])
    config_save_key('watermark.position', original_values['position'])
    config_save_key('watermark.fontsize', original_values['fontsize'])
    config_save_key('watermark.font_color', original_values['color'])
    config_save_key('watermark.opacity', original_values['opacity'])


def record_and_update_title_translate_config(row):
    """处理标题翻译配置并返回原始值用于恢复"""
    from core.config_utils import load_key as config_load_key, save_key as config_save_key
    
    original_values = {
        'enabled': config_load_key('title_translate.enabled', False),
        'target_language': config_load_key('title_translate.target_language', '简体中文'),
        'num_versions': config_load_key('title_translate.num_versions', 3),
    }
    
    # 检查Excel中是否有标题翻译列（向后兼容）
    if 'Title Translate Enabled' in row:
        if not pd.isna(row['Title Translate Enabled']):
            enabled = bool(int(row['Title Translate Enabled']))
            config_save_key('title_translate.enabled', enabled)
    
    if 'Title Translate Language' in row:
        if not pd.isna(row.get('Title Translate Language', '')):
            config_save_key('title_translate.target_language', str(row['Title Translate Language']))
    
    if 'Title Translate Versions' in row:
        if not pd.isna(row.get('Title Translate Versions', '')):
            config_save_key('title_translate.num_versions', int(row['Title Translate Versions']))
    
    return original_values


def restore_title_translate_config(original_values):
    """恢复原始标题翻译配置"""
    from core.config_utils import save_key as config_save_key
    
    config_save_key('title_translate.enabled', original_values['enabled'])
    config_save_key('title_translate.target_language', original_values['target_language'])
    config_save_key('title_translate.num_versions', original_values['num_versions'])


def record_and_update_cover_gen_config(row):
    """处理封面生成配置并返回原始值用于恢复"""
    from core.config_utils import load_key as config_load_key, save_key as config_save_key
    
    original_values = {
        'enabled': config_load_key('cover_gen.enabled', False),
        'title_version': config_load_key('cover_gen.title_version', 1),
    }
    
    # 检查Excel中是否有封面生成列（向后兼容）
    if 'Cover Gen Enabled' in row:
        if not pd.isna(row['Cover Gen Enabled']):
            enabled = bool(int(row['Cover Gen Enabled']))
            config_save_key('cover_gen.enabled', enabled)
    
    if 'Cover Gen Title Version' in row:
        if not pd.isna(row.get('Cover Gen Title Version', '')):
            config_save_key('cover_gen.title_version', int(row['Cover Gen Title Version']))
    
    return original_values


def restore_cover_gen_config(original_values):
    """恢复原始封面生成配置"""
    from core.config_utils import save_key as config_save_key
    
    config_save_key('cover_gen.enabled', original_values['enabled'])
    config_save_key('cover_gen.title_version', original_values['title_version'])


def process_batch():
    if not check_settings():
        raise Exception("Settings check failed")

    df = pd.read_excel('batch/tasks_setting.xlsx')
    for index, row in df.iterrows():
        if pd.isna(row['Status']) or 'Error' in str(row['Status']):
            total_tasks = len(df)
            video_file = row['Video File']
            
            if not pd.isna(row['Status']) and 'Error' in str(row['Status']):
                console.print(Panel(f"Retrying failed task: {video_file}\nTask {index + 1}/{total_tasks}", 
                                 title="[bold yellow]Retry Task", expand=False))
                
                # Restore files from batch/output/ERROR to output
                error_folder = os.path.join('batch', 'output', 'ERROR', os.path.splitext(video_file)[0])
                
                if os.path.exists(error_folder):
                    # Ensure the output folder exists
                    os.makedirs('output', exist_ok=True)
                    
                    # Copy all contents from ERROR folder for the specific video to output
                    for item in os.listdir(error_folder):
                        src_path = os.path.join(error_folder, item)
                        dst_path = os.path.join('output', item)
                        
                        if os.path.isdir(src_path):
                            if os.path.exists(dst_path):
                                shutil.rmtree(dst_path)
                            shutil.copytree(src_path, dst_path)
                        else:
                            if os.path.exists(dst_path):
                                os.remove(dst_path)
                            shutil.copy2(src_path, dst_path)
                            
                    console.print(f"[green]Restored files from ERROR folder for {video_file}")
                else:
                    console.print(f"[yellow]Warning: Error folder not found: {error_folder}")
            else:
                console.print(Panel(f"Now processing task: {video_file}\nTask {index + 1}/{total_tasks}", 
                                 title="[bold blue]Current Task", expand=False))
            
            source_language = row['Source Language']
            target_language = row['Target Language']
            
            original_source_lang, original_target_lang = record_and_update_config(source_language, target_language)
            original_watermark_values = record_and_update_watermark_config(row)
            original_title_translate_values = record_and_update_title_translate_config(row)
            original_cover_gen_values = record_and_update_cover_gen_config(row)
            
            status_msg = "Error: Unknown error"  # 默认状态，避免未定义变量
            try:
                dubbing = 0 if pd.isna(row['Dubbing']) else int(row['Dubbing'])
                is_retry = not pd.isna(row['Status']) and 'Error' in str(row['Status'])
                status, error_step, error_message = process_video(video_file, dubbing, is_retry)
                status_msg = "Done" if status else f"Error: {error_step} - {error_message}"
            except KeyboardInterrupt:
                status_msg = "Error: Process interrupted by user"
                console.print(f"[bold red]Process interrupted for {video_file}")
                raise  # 重新抛出KeyboardInterrupt让程序退出
            except Exception as e:
                status_msg = f"Error: Unhandled exception - {str(e)}"
                console.print(f"[bold red]Error processing {video_file}: {status_msg}")
            finally:
                update_key('whisper.language', original_source_lang)
                update_key('target_language', original_target_lang)
                restore_watermark_config(original_watermark_values)
                restore_title_translate_config(original_title_translate_values)
                restore_cover_gen_config(original_cover_gen_values)
                
                # 清理状态消息中的特殊字符，确保可以保存到Excel
                clean_status = clean_status_message(status_msg)
                df.at[index, 'Status'] = clean_status
                
                try:
                    df.to_excel('batch/tasks_setting.xlsx', index=False)
                except Exception as excel_error:
                    console.print(f"[yellow]Warning: Failed to save Excel status, using fallback: {excel_error}")
                    # 如果还是失败，使用更简单的状态
                    df.at[index, 'Status'] = "Error: See console for details" if not status else "Done"
                    df.to_excel('batch/tasks_setting.xlsx', index=False)
                
                gc.collect()
                
                time.sleep(1)
        else:
            print(f"Skipping task: {row['Video File']} - Status: {row['Status']}")

    console.print(Panel("All tasks processed!\nCheck out in `batch/output`!", 
                       title="[bold green]Batch Processing Complete", expand=False))

if __name__ == "__main__":
    process_batch()