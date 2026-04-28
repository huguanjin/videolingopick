import os
import sys
from functools import partial
from rich.panel import Panel
from rich.console import Console
import shutil

# 添加项目根目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
sys.path.insert(0, project_root)

from core.st_utils.imports_and_utils import *
from core.utils.onekeycleanup import cleanup
from core.step13_add_watermark import watermark_main
from core.step14_translate_title import translate_title_main
from core.step15_generate_cover import generate_cover_main
from core.step6_5_remove_ad_segments import remove_ad_segments_main, remove_ads_from_video
from core.config_utils import load_key
from core import (
    _1_ytdlp, _2_asr, _3_1_split_nlp, _3_2_split_meaning,
    _4_1_summarize, _4_2_translate, _5_split_sub, _6_gen_sub,
    _7_sub_into_vid, _8_1_audio_task, _8_2_dub_chunks,
    _9_refer_audio, _10_gen_audio, _11_merge_audio, _12_dub_to_vid
)

console = Console()

INPUT_DIR = 'batch/input'
OUTPUT_DIR = 'output'
SAVE_DIR = 'batch/output'
ERROR_OUTPUT_DIR = 'batch/output/ERROR'
YTB_RESOLUTION_KEY = "ytb_resolution"

def process_video(file, dubbing=False, is_retry=False):
    if not is_retry:
        prepare_output_folder(OUTPUT_DIR)
    
    text_steps = [
        ("🎥 Processing input file", partial(process_input_file, file)),
        ("🎙️ Transcribing with Whisper", partial(_2_asr.transcribe)),
        ("✂️ Splitting sentences", split_sentences),
        ("📝 Summarizing and translating", summarize_and_translate),
        ("⚡ Processing and aligning subtitles", process_and_align_subtitles),
    ]
    
    # Add ad removal step if enabled (after subtitles are generated, before merging to video)
    ad_remove_enabled = load_key('ad_remove.enabled', False)
    if ad_remove_enabled:
        text_steps.append(("🚫 Removing ad segments", remove_ad_segments_main))
    
    text_steps.append(("🎬 Merging subtitles to video", _7_sub_into_vid.merge_subtitles_to_video))
    
    if dubbing:
        dubbing_steps = [
            ("🔊 Generating audio tasks", gen_audio_tasks),
            ("🎵 Extracting reference audio", _9_refer_audio.extract_refer_audio_main),
            ("🗣️ Generating audio", _10_gen_audio.gen_audio),
            ("🔄 Merging full audio", _11_merge_audio.merge_full_audio),
            ("🎞️ Merging dubbing to video", _12_dub_to_vid.merge_video_audio),
        ]
        text_steps.extend(dubbing_steps)
    
    # Add video ad trimming step if enabled (after all videos are generated)
    if ad_remove_enabled:
        text_steps.append(("✂️ Trimming ads from videos", trim_ads_from_final_videos))
    
    # Add title translation step if enabled
    title_translate_enabled = load_key('title_translate.enabled', False)
    if title_translate_enabled:
        text_steps.append(("📝 Translating video title", translate_video_title))

    # Add cover generation step if enabled (after title translation)
    cover_gen_enabled = load_key('cover_gen.enabled', False)
    if cover_gen_enabled:
        text_steps.append(("🖼️ Generating cover images", generate_cover_images))

    # Add watermark step at the end if enabled
    watermark_enabled = load_key('watermark.enabled', False)
    if watermark_enabled:
        text_steps.append(("🎨 Adding watermark", add_watermark))
    
    current_step = ""
    for step_name, step_func in text_steps:
        current_step = step_name
        for attempt in range(3):
            try:
                console.print(Panel(
                    f"[bold green]{step_name}[/]",
                    subtitle=f"Attempt {attempt + 1}/3" if attempt > 0 else None,
                    border_style="blue"
                ))
                result = step_func()
                if result is not None:
                    globals().update(result)
                break
            except Exception as e:
                if attempt == 2:
                    error_panel = Panel(
                        f"[bold red]Error in step '{current_step}':[/]\n{str(e)}",
                        border_style="red"
                    )
                    console.print(error_panel)
                    cleanup(ERROR_OUTPUT_DIR, OUTPUT_DIR)  # 传入源目录参数
                    return False, current_step, str(e)
                console.print(Panel(
                    f"[yellow]Attempt {attempt + 1} failed. Retrying...[/]",
                    border_style="yellow"
                ))
    
    console.print(Panel("[bold green]All steps completed successfully! 🎉[/]", border_style="green"))
    cleanup(SAVE_DIR, OUTPUT_DIR)  # 传入源目录参数
    return True, "", ""

def prepare_output_folder(output_folder):
    if os.path.exists(output_folder):
        shutil.rmtree(output_folder)
    os.makedirs(output_folder)

def process_input_file(file):
    if file.startswith('http'):
        _1_ytdlp.download_video_ytdlp(file, resolution=load_key(YTB_RESOLUTION_KEY, 'best'))
        video_file = _1_ytdlp.find_video_files()
    else:
        input_file = os.path.join('batch', 'input', file)
        output_file = os.path.join(OUTPUT_DIR, file)
        shutil.copy(input_file, output_file)
        video_file = output_file
    return {'video_file': video_file}

def split_sentences():
    _3_1_split_nlp.split_by_spacy()
    _3_2_split_meaning.split_sentences_by_meaning()

def summarize_and_translate():
    _4_1_summarize.get_summary()
    _4_2_translate.translate_all()
    
    # 翻译完成后检查并修复Unicode编码问题
    fixed_count = verify_and_fix_unicode_encoding()
    if fixed_count > 0:
        console.print(f"[green]📝 翻译阶段修复了 {fixed_count} 个Unicode编码问题[/green]")

def process_and_align_subtitles():
    _5_split_sub.split_for_sub_main()
    _6_gen_sub.align_timestamp_main()

def gen_audio_tasks():
    _8_1_audio_task.gen_audio_task_main()
    _8_2_dub_chunks.gen_dub_chunks()

def trim_ads_from_final_videos():
    """从最终生成的视频中剪裁广告片段"""
    import os
    
    # 处理字幕视频
    sub_video = os.path.join(OUTPUT_DIR, 'output_sub.mp4')
    if os.path.exists(sub_video):
        console.print("[cyan]✂️ 正在从字幕视频中移除广告片段...[/cyan]")
        remove_ads_from_video(sub_video)
    
    # 处理配音视频
    dub_video = os.path.join(OUTPUT_DIR, 'output_dub.mp4')
    if os.path.exists(dub_video):
        console.print("[cyan]✂️ 正在从配音视频中移除广告片段...[/cyan]")
        remove_ads_from_video(dub_video)
    
    console.print("[green]✅ 视频广告片段剪裁完成[/green]")

def translate_video_title():
    """翻译YouTube视频标题为B站中文标题"""
    try:
        result = translate_title_main(OUTPUT_DIR)
        if result:
            console.print(f"[green]✅ 标题翻译成功！生成了 {len(result['translated_titles'])} 个版本[/green]")
        else:
            console.print("[yellow]⚠️ 标题翻译跳过（未找到原始标题或功能已禁用）[/yellow]")
    except Exception as e:
        console.print(f"[yellow]⚠️ 标题翻译失败（非致命错误，继续处理）: {e}[/yellow]")

def generate_cover_images():
    """生成B站风格翻译封面图片"""
    try:
        result = generate_cover_main(OUTPUT_DIR)
        if result:
            covers = result.get('cover_paths', {})
            console.print(f"[green]✅ 封面生成成功！生成了 {len(covers)} 张封面图片[/green]")
        else:
            console.print("[yellow]⚠️ 封面生成跳过（未找到原始封面/标题或功能已禁用）[/yellow]")
    except Exception as e:
        console.print(f"[yellow]⚠️ 封面生成失败（非致命错误，继续处理）: {e}[/yellow]")

def add_watermark():
    """添加水印到视频"""
    try:
        # 读取水印配置
        watermark_text = load_key('watermark.text', 'VideoLingo')
        position = load_key('watermark.position', 'topcenter')
        fontsize = load_key('watermark.fontsize', 17)  # 基准字体大小(1080p)，会根据视频分辨率自动缩放
        font_color = load_key('watermark.font_color', 'white')
        opacity = load_key('watermark.opacity', 1.0)
        duration = load_key('watermark.duration', 15)
        
        # 调用水印主函数并传递参数
        result = watermark_main(
            watermark_text=watermark_text,
            position=position,
            fontsize=fontsize,
            font_color=font_color,
            opacity=opacity,
            duration=duration
        )
        
        # 检查结果
        if result is not None and len(result) > 0:
            console.print(f"[green]✅ 水印添加成功！处理了 {len(result)} 个视频文件[/green]")
            return None  # 返回None确保批处理器认为成功
        else:
            raise Exception("水印添加失败：未找到可处理的视频文件")
            
    except Exception as e:
        console.print(f"[red]❌ 水印添加过程中发生错误: {str(e)}[/red]")
        raise e

def verify_and_fix_unicode_encoding():
    """验证并修复翻译结果中的Unicode编码问题"""
    import json
    import glob
    
    fixed_files = []
    
    # 检查输出目录中的关键文件
    files_to_check = [
        'output/*.json',
        'output/*.srt', 
        'output/*.txt'
    ]
    
    for pattern in files_to_check:
        for file_path in glob.glob(pattern):
            if os.path.exists(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    if '\\u' in content:
                        console.print(f"[yellow]⚠️ 发现Unicode编码问题: {file_path}[/yellow]")
                        
                        if file_path.endswith('.json'):
                            # 修复JSON文件
                            data = json.loads(content)
                            with open(file_path, 'w', encoding='utf-8') as f:
                                json.dump(data, f, ensure_ascii=False, indent=2)
                        else:
                            # 修复SRT和TXT文件
                            try:
                                decoded_content = content.encode().decode('unicode_escape')
                                with open(file_path, 'w', encoding='utf-8') as f:
                                    f.write(decoded_content)
                            except:
                                # 逐行处理，避免整体解码错误
                                lines = content.split('\n')
                                fixed_lines = []
                                for line in lines:
                                    try:
                                        if '\\u' in line:
                                            fixed_line = line.encode().decode('unicode_escape')
                                            fixed_lines.append(fixed_line)
                                        else:
                                            fixed_lines.append(line)
                                    except:
                                        fixed_lines.append(line)
                                
                                with open(file_path, 'w', encoding='utf-8') as f:
                                    f.write('\n'.join(fixed_lines))
                        
                        fixed_files.append(file_path)
                        console.print(f"[green]✅ 已修复Unicode编码: {file_path}[/green]")
                        
                except Exception as e:
                    console.print(f"[red]修复Unicode编码失败 {file_path}: {e}[/red]")
    
    if fixed_files:
        console.print(f"[green]✅ 修复了 {len(fixed_files)} 个文件的Unicode编码问题[/green]")
    
    return len(fixed_files)
