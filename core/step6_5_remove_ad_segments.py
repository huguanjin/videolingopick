"""
广告片段移除模块
通过大模型识别字幕文件中的广告/营销内容，并使用 FFmpeg 剪裁视频

工作流程：
1. 在字幕生成后（step6之后）调用大模型分析，识别广告时间段
2. 保存检测结果到 ad_detection_result.json
3. 对字幕文件进行裁剪，移除广告片段对应的字幕
4. 后续 step7 合成视频时，会使用裁剪后的字幕

原理：利用大模型分析字幕内容，识别其中的广告/营销内容片段，
包括赞助商广告、订阅提醒、社交媒体推广等，然后从字幕和视频中移除这些片段
"""

import os
import sys
import re
import subprocess
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich import print as rprint
from rich.panel import Panel
from core.utils import ask_gpt, load_key, update_key
from core.utils.models import _OUTPUT_DIR

# 广告检测结果文件
AD_DETECTION_RESULT = f"{_OUTPUT_DIR}/log/ad_detection_result.json"

# 默认广告识别提示词
DEFAULT_AD_DETECTION_PROMPT = """你是一个专业的视频内容分析助手。请分析以下双语字幕文件内容，识别其中包含**广告、营销推广、赞助商内容、自我宣传**的片段。

广告/营销内容的特征包括但不限于：
1. 产品推广和促销（如优惠码、折扣、链接）
2. 赞助商声明（如 "This video is sponsored by..."）
3. 频道订阅提醒（如 "Subscribe to my channel", "点击订阅"）
4. 社交媒体宣传（如 "Follow me on Twitter/Instagram"）
5. 商品/服务推销（如 VPN、课程、软件等）
6. 会员/Patreon 宣传
7. 其他与主要视频内容无关的营销信息

**重要规则：**
- 只标记明确的广告/营销内容，不要标记正常的视频内容
- 如果整个视频都是产品评测或教程，那不算广告，除非有明确的推广语句
- 提供精确的时间范围（开始时间和结束时间）
- 时间格式必须是 "HH:MM:SS,mmm"（小时:分钟:秒,毫秒）

**片尾订阅邀请识别（特殊规则）：**
请特别注意识别视频**片尾部分**的订阅邀请/结束语内容，这类内容通常出现在视频末尾，特征包括：
1. 邀请订阅频道（如 "Don't forget to subscribe", "记得订阅", "Hit the subscribe button"）
2. 感谢观看的结束语（如 "Thanks for watching", "感谢收看"）
3. 预告下期内容（如 "See you in the next video", "下期再见"）
4. 邀请点赞/评论/分享（如 "Leave a like", "Comment below"）
5. 结束寒暄与道别

如果检测到片尾有这类订阅邀请/结束语内容，请在 "outro_trim_start" 字段中提供开始时间，从该时间点到视频结尾的所有内容都将被移除。
注意：这个字段只针对视频**末尾连续的**订阅邀请/结束语，不要把视频中间的订阅提醒标记到这里（中间的应该放到 ad_segments 中）。

字幕内容如下：
```
{subtitle_content}
```

请以 JSON 格式返回分析结果：
{{
    "has_ads": true/false,
    "ad_segments": [
        {{
            "start_time": "00:00:00,000",
            "end_time": "00:00:30,000",
            "reason": "赞助商广告",
            "content_preview": "这部分的字幕内容预览..."
        }}
    ],
    "outro_trim_start": "00:10:30,000 或 null",
    "outro_reason": "片尾订阅邀请/结束语的描述，如果没有则为null",
    "analysis_summary": "对广告内容的简要总结，如果没有广告则说明'未检测到广告内容'"
}}

如果没有检测到广告内容，返回：
{{
    "has_ads": false,
    "ad_segments": [],
    "outro_trim_start": null,
    "outro_reason": null,
    "analysis_summary": "未检测到广告内容"
}}
"""


def get_ad_remove_config():
    """获取广告移除的配置
    
    Returns:
        dict: 包含 enabled, min_duration, prompt 的配置字典
    """
    # 获取广告移除配置
    enabled = load_key("ad_remove.enabled", False)
    min_duration = load_key("ad_remove.min_duration", 10)  # 默认最小10秒
    custom_prompt = load_key("ad_remove.prompt", "")
    
    return {
        "enabled": enabled,
        "min_duration": min_duration,
        "prompt": custom_prompt if custom_prompt else DEFAULT_AD_DETECTION_PROMPT
    }


def parse_srt_time(time_str):
    """将 SRT 时间格式转换为秒数
    
    Args:
        time_str: SRT 时间格式字符串 "HH:MM:SS,mmm"
    
    Returns:
        float: 秒数
    """
    time_str = time_str.strip()
    time_str = time_str.replace('.', ',')
    
    pattern = r'(\d+):(\d+):(\d+),(\d+)'
    match = re.match(pattern, time_str)
    if not match:
        raise ValueError(f"无法解析时间格式: {time_str}")
    
    hours, minutes, seconds, milliseconds = map(int, match.groups())
    total_seconds = hours * 3600 + minutes * 60 + seconds + milliseconds / 1000
    return total_seconds


def seconds_to_srt_time(seconds):
    """将秒数转换为 SRT 时间格式
    
    Args:
        seconds: 秒数
    
    Returns:
        str: SRT 时间格式字符串 "HH:MM:SS,mmm"
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    milliseconds = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def seconds_to_ffmpeg_time(seconds):
    """将秒数转换为 FFmpeg 时间格式"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"


def read_subtitle_file(srt_path):
    """读取字幕文件内容"""
    if not os.path.exists(srt_path):
        raise FileNotFoundError(f"字幕文件不存在: {srt_path}")
    
    with open(srt_path, 'r', encoding='utf-8') as f:
        return f.read()


def parse_srt_file(srt_content):
    """解析 SRT 字幕文件内容
    
    Args:
        srt_content: SRT 文件内容字符串
    
    Returns:
        list: 字幕条目列表，每个条目包含 {index, start, end, text}
    """
    entries = []
    blocks = re.split(r'\n\n+', srt_content.strip())
    
    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) >= 3:
            try:
                index = int(lines[0])
                time_match = re.match(r'(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})', lines[1])
                if time_match:
                    start_time = time_match.group(1)
                    end_time = time_match.group(2)
                    text = '\n'.join(lines[2:])
                    entries.append({
                        'index': index,
                        'start': start_time,
                        'end': end_time,
                        'start_seconds': parse_srt_time(start_time),
                        'end_seconds': parse_srt_time(end_time),
                        'text': text
                    })
            except (ValueError, AttributeError):
                continue
    
    return entries


def write_srt_file(entries, output_path):
    """将字幕条目写入 SRT 文件
    
    Args:
        entries: 字幕条目列表
        output_path: 输出文件路径
    """
    with open(output_path, 'w', encoding='utf-8') as f:
        for i, entry in enumerate(entries, 1):
            f.write(f"{i}\n")
            f.write(f"{entry['start']} --> {entry['end']}\n")
            f.write(f"{entry['text']}\n\n")


def detect_ad_segments(subtitle_content, custom_config=None):
    """使用大模型检测字幕中的广告片段
    
    Args:
        subtitle_content: 字幕文件内容
        custom_config: 可选的自定义配置
    
    Returns:
        dict: 包含广告片段信息的字典
    """
    # 获取配置
    if custom_config:
        config = custom_config
    else:
        config = get_ad_remove_config()
    
    # 构建提示词
    prompt_template = config.get("prompt") or DEFAULT_AD_DETECTION_PROMPT
    prompt = prompt_template.replace("{subtitle_content}", subtitle_content)
    
    rprint(Panel("🔍 正在使用大模型分析字幕内容，识别广告片段...", title="广告检测", border_style="blue"))
    
    try:
        result = ask_gpt(
            prompt=prompt,
            resp_type="json",
            log_title="ad_detection"
        )
        
        # 过滤掉持续时间小于阈值的广告片段
        min_duration = config.get("min_duration", 10)
        if result.get("has_ads") and result.get("ad_segments"):
            filtered_segments = []
            filtered_out = []
            
            for seg in result["ad_segments"]:
                try:
                    start = parse_srt_time(seg["start_time"])
                    end = parse_srt_time(seg["end_time"])
                    duration = end - start
                    if duration >= min_duration:
                        filtered_segments.append(seg)
                    else:
                        filtered_out.append(f"{seg.get('reason', '广告')}({duration:.1f}秒)")
                except Exception:
                    # 时间解析失败则保留该片段
                    filtered_segments.append(seg)
            
            if filtered_out:
                rprint(f"[yellow]⏭️ 已过滤 {len(filtered_out)} 个短广告片段（<{min_duration}秒）: {', '.join(filtered_out)}[/yellow]")
            
            result["ad_segments"] = filtered_segments
            result["has_ads"] = len(filtered_segments) > 0
            if not result["has_ads"] and not result.get("outro_trim_start"):
                result["analysis_summary"] = f"检测到的广告片段均小于{min_duration}秒，已自动过滤"
        
        rprint(f"[green]✅ 广告检测完成[/green]")
        rprint(f"[cyan]分析结果: {result.get('analysis_summary', 'N/A')}[/cyan]")
        
        # 输出检测到的广告片段详情
        if result.get("has_ads") and result.get("ad_segments"):
            rprint(f"[yellow]⚠️ 检测到 {len(result['ad_segments'])} 个广告片段：[/yellow]")
            for i, seg in enumerate(result["ad_segments"]):
                rprint(f"  [{i+1}] {seg.get('start_time', 'N/A')} - {seg.get('end_time', 'N/A')}: {seg.get('reason', 'N/A')}")
        
        # 输出片尾截断信息
        outro_trim_start = result.get('outro_trim_start')
        if outro_trim_start:
            rprint(f"[yellow]✂️ 片尾截断点: {outro_trim_start}[/yellow]")
            rprint(f"  原因: {result.get('outro_reason', 'N/A')}")
        
        return result
        
    except Exception as e:
        rprint(f"[red]❌ 广告检测失败: {str(e)}[/red]")
        return {"has_ads": False, "ad_segments": [], "analysis_summary": f"检测失败: {str(e)}"}


def is_time_in_ad_segments(time_seconds, ad_segments, outro_trim_start=None):
    """检查给定时间点是否在广告片段内
    
    Args:
        time_seconds: 时间点（秒）
        ad_segments: 广告片段列表
        outro_trim_start: 片尾截断开始时间（秒）
    
    Returns:
        bool: 是否在广告片段内
    """
    # 检查是否在片尾截断区域
    if outro_trim_start is not None and time_seconds >= outro_trim_start:
        return True
    
    # 检查是否在广告片段内
    for seg in ad_segments:
        try:
            start = parse_srt_time(seg["start_time"])
            end = parse_srt_time(seg["end_time"])
            if start <= time_seconds <= end:
                return True
        except Exception:
            continue
    
    return False


def filter_subtitles_by_ad_segments(srt_entries, ad_segments, outro_trim_start=None):
    """根据广告片段过滤字幕条目
    
    Args:
        srt_entries: 字幕条目列表
        ad_segments: 广告片段列表
        outro_trim_start: 片尾截断开始时间（秒）
    
    Returns:
        list: 过滤后的字幕条目列表
    """
    filtered_entries = []
    removed_count = 0
    
    for entry in srt_entries:
        start_sec = entry['start_seconds']
        end_sec = entry['end_seconds']
        mid_sec = (start_sec + end_sec) / 2
        
        # 如果字幕中点在广告片段内，则移除该字幕
        if is_time_in_ad_segments(mid_sec, ad_segments, outro_trim_start):
            removed_count += 1
            continue
        
        filtered_entries.append(entry)
    
    if removed_count > 0:
        rprint(f"[cyan]📝 已移除 {removed_count} 条广告相关字幕[/cyan]")
    
    return filtered_entries


def get_video_duration(video_path):
    """获取视频时长"""
    cmd = [
        'ffprobe', '-v', 'error',
        '-show_entries', 'format=duration',
        '-of', 'default=noprint_wrappers=1:nokey=1',
        video_path
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"无法获取视频时长: {result.stderr}")
    
    return float(result.stdout.strip())


def generate_keep_segments(ad_segments, video_duration, outro_trim_start=None):
    """根据广告片段生成需要保留的视频片段
    
    Args:
        ad_segments: 广告片段列表 [{"start_time": "...", "end_time": "..."}]
        video_duration: 视频总时长（秒）
        outro_trim_start: 片尾截断开始时间（秒）
    
    Returns:
        list: 需要保留的片段列表 [(start, end), ...]
    """
    # 确定有效的视频结束时间
    effective_end = video_duration
    if outro_trim_start is not None and outro_trim_start < video_duration:
        effective_end = outro_trim_start
        rprint(f"[cyan]📍 片尾截断点: {seconds_to_ffmpeg_time(outro_trim_start)}，视频将在此处结束[/cyan]")
    
    if not ad_segments:
        return [(0, effective_end)]
    
    # 将广告时间转换为秒数并排序
    ad_ranges = []
    for segment in ad_segments:
        try:
            start = parse_srt_time(segment['start_time'])
            end = parse_srt_time(segment['end_time'])
            
            if start >= effective_end:
                continue
            elif end > effective_end:
                ad_ranges.append((start, effective_end))
            else:
                ad_ranges.append((start, end))
        except Exception:
            continue
    
    ad_ranges.sort(key=lambda x: x[0])
    
    # 合并重叠的广告片段
    merged_ads = []
    for start, end in ad_ranges:
        if merged_ads and start <= merged_ads[-1][1]:
            merged_ads[-1] = (merged_ads[-1][0], max(merged_ads[-1][1], end))
        else:
            merged_ads.append((start, end))
    
    # 生成保留片段
    keep_segments = []
    current_pos = 0
    
    for ad_start, ad_end in merged_ads:
        if current_pos < ad_start:
            keep_segments.append((current_pos, ad_start))
        current_pos = ad_end
    
    if current_pos < effective_end:
        keep_segments.append((current_pos, effective_end))
    
    return keep_segments


def trim_video_segments(input_video, output_video, keep_segments):
    """使用 FFmpeg 剪裁视频，移除广告片段
    
    Args:
        input_video: 输入视频路径
        output_video: 输出视频路径
        keep_segments: 需要保留的片段列表 [(start, end), ...]
    
    Returns:
        bool: 是否成功
    """
    if not keep_segments:
        rprint("[yellow]⚠️ 没有需要保留的片段[/yellow]")
        return False
    
    if len(keep_segments) == 1 and keep_segments[0][0] == 0:
        video_duration = get_video_duration(input_video)
        if abs(keep_segments[0][1] - video_duration) < 1:
            rprint("[yellow]⚠️ 视频不需要剪裁[/yellow]")
            return False
    
    rprint(f"[bold blue]✂️ 开始剪裁视频: {os.path.basename(input_video)}[/bold blue]")
    rprint(f"[cyan]  保留 {len(keep_segments)} 个片段[/cyan]")
    
    output_dir = os.path.dirname(output_video)
    temp_files = []
    concat_list_path = os.path.join(output_dir, f'concat_list_{os.path.basename(input_video)}.txt')
    
    try:
        ffmpeg_gpu = load_key("ffmpeg_gpu", False)
        
        # 为每个保留片段创建临时文件
        for i, (start, end) in enumerate(keep_segments):
            temp_file = os.path.join(output_dir, f'temp_segment_{os.path.basename(input_video)}_{i}.mp4')
            temp_files.append(temp_file)
            
            rprint(f"[cyan]  片段 {i+1}/{len(keep_segments)}: {seconds_to_ffmpeg_time(start)} - {seconds_to_ffmpeg_time(end)}[/cyan]")
            
            cmd = [
                'ffmpeg', '-hwaccel', 'auto',
                '-ss', seconds_to_ffmpeg_time(start),
                '-i', input_video,
                '-t', str(end - start),
                '-c:v', 'h264_nvenc' if ffmpeg_gpu else 'libx264',
                '-c:a', 'aac',
                '-y', temp_file
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                rprint(f"[red]❌ 提取片段失败: {result.stderr}[/red]")
                raise RuntimeError(f"FFmpeg 错误: {result.stderr}")
        
        # 创建 concat 列表文件
        with open(concat_list_path, 'w', encoding='utf-8') as f:
            for temp_file in temp_files:
                abs_path = os.path.abspath(temp_file).replace('\\', '/')
                f.write(f"file '{abs_path}'\n")
        
        # 合并所有片段
        rprint("[cyan]  合并视频片段...[/cyan]")
        concat_list_abs = os.path.abspath(concat_list_path).replace('\\', '/')
        output_video_abs = os.path.abspath(output_video).replace('\\', '/')
        
        concat_cmd = [
            'ffmpeg', '-f', 'concat', '-safe', '0',
            '-i', concat_list_abs,
            '-c', 'copy',
            '-y', output_video_abs
        ]
        
        result = subprocess.run(concat_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            rprint(f"[red]❌ 合并视频失败: {result.stderr}[/red]")
            raise RuntimeError(f"FFmpeg 合并错误: {result.stderr}")
        
        rprint(f"[bold green]✅ 视频剪裁完成: {os.path.basename(output_video)}[/bold green]")
        return True
        
    finally:
        # 清理临时文件
        for temp_file in temp_files:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        if os.path.exists(concat_list_path):
            os.remove(concat_list_path)


def analyze_ad_segments():
    """分析字幕文件，识别广告片段并保存结果
    
    这个函数应该在字幕生成后（step6之后）调用
    
    Returns:
        dict: 广告检测结果
    """
    config = get_ad_remove_config()
    
    if not config.get("enabled", False):
        rprint("[yellow]⚠️ 广告移除功能未启用，跳过分析[/yellow]")
        return None
    
    rprint(Panel("🔍 开始分析字幕中的广告片段...", title="广告检测", border_style="magenta"))
    
    # 读取双语字幕文件
    src_trans_srt = os.path.join(_OUTPUT_DIR, 'src_trans.srt')
    if not os.path.exists(src_trans_srt):
        # 尝试单独的字幕文件
        src_srt = os.path.join(_OUTPUT_DIR, 'src.srt')
        trans_srt = os.path.join(_OUTPUT_DIR, 'trans.srt')
        
        if os.path.exists(src_srt):
            src_trans_srt = src_srt
        elif os.path.exists(trans_srt):
            src_trans_srt = trans_srt
        else:
            rprint(f"[red]❌ 字幕文件不存在，请先执行字幕生成步骤[/red]")
            return None
    
    subtitle_content = read_subtitle_file(src_trans_srt)
    
    # 使用大模型检测广告
    detection_result = detect_ad_segments(subtitle_content, config)
    
    # 保存检测结果
    os.makedirs(os.path.dirname(AD_DETECTION_RESULT), exist_ok=True)
    with open(AD_DETECTION_RESULT, 'w', encoding='utf-8') as f:
        json.dump(detection_result, f, ensure_ascii=False, indent=2)
    rprint(f"[cyan]📝 检测结果已保存: {AD_DETECTION_RESULT}[/cyan]")
    
    return detection_result


def remove_ads_from_subtitles():
    """根据广告检测结果，从字幕文件中移除广告片段
    
    Returns:
        bool: 是否成功处理
    """
    config = get_ad_remove_config()
    
    if not config.get("enabled", False):
        return False
    
    # 读取广告检测结果
    if not os.path.exists(AD_DETECTION_RESULT):
        rprint("[yellow]⚠️ 未找到广告检测结果，请先执行广告分析[/yellow]")
        return False
    
    with open(AD_DETECTION_RESULT, 'r', encoding='utf-8') as f:
        detection_result = json.load(f)
    
    ad_segments = detection_result.get('ad_segments', [])
    outro_trim_start_str = detection_result.get('outro_trim_start')
    
    # 解析片尾截断时间
    outro_trim_start = None
    if outro_trim_start_str:
        try:
            outro_trim_start = parse_srt_time(outro_trim_start_str)
        except Exception as e:
            rprint(f"[yellow]⚠️ 解析片尾截断时间失败: {e}[/yellow]")
    
    # 如果没有广告，直接返回
    if not ad_segments and outro_trim_start is None:
        rprint("[green]✅ 无广告片段，无需处理字幕[/green]")
        return True
    
    rprint(Panel("📝 开始从字幕文件中移除广告片段...", title="字幕处理", border_style="blue"))
    
    # 处理 output 目录下的字幕文件
    srt_files = ['src.srt', 'trans.srt', 'src_trans.srt', 'trans_src.srt']
    
    for srt_name in srt_files:
        srt_path = os.path.join(_OUTPUT_DIR, srt_name)
        if not os.path.exists(srt_path):
            continue
        
        rprint(f"[cyan]处理: {srt_name}[/cyan]")
        
        # 读取并解析字幕
        srt_content = read_subtitle_file(srt_path)
        entries = parse_srt_file(srt_content)
        
        # 备份原始文件（如果备份已存在则先删除）
        backup_path = srt_path.replace('.srt', '_with_ads.srt')
        if os.path.exists(backup_path):
            os.remove(backup_path)
        os.rename(srt_path, backup_path)
        
        # 过滤广告字幕
        filtered_entries = filter_subtitles_by_ad_segments(entries, ad_segments, outro_trim_start)
        
        # 写入新字幕文件
        write_srt_file(filtered_entries, srt_path)
        rprint(f"[green]✅ 已保存: {srt_name} (原文件备份为 {os.path.basename(backup_path)})[/green]")
    
    # 处理 output/audio 目录下的配音字幕文件
    audio_srt_files = ['src_subs_for_audio.srt', 'trans_subs_for_audio.srt']
    audio_dir = os.path.join(_OUTPUT_DIR, 'audio')
    
    for srt_name in audio_srt_files:
        srt_path = os.path.join(audio_dir, srt_name)
        if not os.path.exists(srt_path):
            continue
        
        rprint(f"[cyan]处理配音字幕: {srt_name}[/cyan]")
        
        # 读取并解析字幕
        srt_content = read_subtitle_file(srt_path)
        entries = parse_srt_file(srt_content)
        
        # 备份原始文件（如果备份已存在则先删除）
        backup_path = srt_path.replace('.srt', '_with_ads.srt')
        if os.path.exists(backup_path):
            os.remove(backup_path)
        os.rename(srt_path, backup_path)
        
        # 过滤广告字幕
        filtered_entries = filter_subtitles_by_ad_segments(entries, ad_segments, outro_trim_start)
        
        # 写入新字幕文件
        write_srt_file(filtered_entries, srt_path)
        rprint(f"[green]✅ 已保存: {srt_name} (原文件备份为 {os.path.basename(backup_path)})[/green]")
    
    # 处理翻译结果Excel文件（配音任务依赖这些文件）
    excel_files = [
        'output/log/translation_results.xlsx',
        'output/log/translation_results_for_subtitles.xlsx',
        'output/log/translation_results_remerged.xlsx'
    ]
    
    for excel_path in excel_files:
        if not os.path.exists(excel_path):
            continue
        
        rprint(f"[cyan]处理翻译结果: {os.path.basename(excel_path)}[/cyan]")
        
        try:
            import pandas as pd
            df = pd.read_excel(excel_path)
            
            # 备份原始文件（如果备份已存在则先删除）
            backup_path = excel_path.replace('.xlsx', '_with_ads.xlsx')
            if os.path.exists(backup_path):
                os.remove(backup_path)
            os.rename(excel_path, backup_path)
            
            # 过滤掉广告行（基于时间戳，如果有的话）
            # 检查是否有时间相关的列
            time_columns = [col for col in df.columns if 'start' in col.lower() or 'time' in col.lower()]
            
            if time_columns and len(df) > 0:
                # 根据行索引过滤（与字幕索引对应）
                # 获取被移除的字幕索引
                src_srt_backup = os.path.join(_OUTPUT_DIR, 'src_with_ads.srt')
                if os.path.exists(src_srt_backup):
                    original_content = read_subtitle_file(src_srt_backup)
                    original_entries = parse_srt_file(original_content)
                    
                    # 找出被移除的索引
                    removed_indices = set()
                    for entry in original_entries:
                        mid_sec = (entry['start_seconds'] + entry['end_seconds']) / 2
                        if is_time_in_ad_segments(mid_sec, ad_segments, outro_trim_start):
                            removed_indices.add(entry['index'] - 1)  # 转换为0-based索引
                    
                    # 过滤DataFrame
                    if removed_indices:
                        df_filtered = df.drop(index=[i for i in removed_indices if i < len(df)], errors='ignore')
                        df_filtered = df_filtered.reset_index(drop=True)
                        df_filtered.to_excel(excel_path, index=False)
                        rprint(f"[green]✅ 已保存: {os.path.basename(excel_path)} (移除了 {len(removed_indices)} 行)[/green]")
                    else:
                        df.to_excel(excel_path, index=False)
                else:
                    df.to_excel(excel_path, index=False)
            else:
                df.to_excel(excel_path, index=False)
                
        except Exception as e:
            rprint(f"[yellow]⚠️ 处理 {os.path.basename(excel_path)} 时出错: {e}[/yellow]")
            # 恢复备份
            if os.path.exists(backup_path) and not os.path.exists(excel_path):
                os.rename(backup_path, excel_path)
    
    return True


def remove_ads_from_video(input_video, output_video=None):
    """从视频中移除广告片段
    
    Args:
        input_video: 输入视频路径
        output_video: 输出视频路径（可选，默认覆盖原文件）
    
    Returns:
        bool: 是否成功
    """
    config = get_ad_remove_config()
    
    if not config.get("enabled", False):
        return False
    
    # 读取广告检测结果
    if not os.path.exists(AD_DETECTION_RESULT):
        rprint("[yellow]⚠️ 未找到广告检测结果[/yellow]")
        return False
    
    with open(AD_DETECTION_RESULT, 'r', encoding='utf-8') as f:
        detection_result = json.load(f)
    
    ad_segments = detection_result.get('ad_segments', [])
    outro_trim_start_str = detection_result.get('outro_trim_start')
    
    # 解析片尾截断时间
    outro_trim_start = None
    if outro_trim_start_str:
        try:
            outro_trim_start = parse_srt_time(outro_trim_start_str)
        except Exception:
            pass
    
    if not ad_segments and outro_trim_start is None:
        rprint("[green]✅ 无广告片段，无需处理视频[/green]")
        return True
    
    if not os.path.exists(input_video):
        rprint(f"[yellow]⚠️ 视频文件不存在: {input_video}[/yellow]")
        return False
    
    # 获取视频时长
    video_duration = get_video_duration(input_video)
    
    # 生成保留片段
    keep_segments = generate_keep_segments(ad_segments, video_duration, outro_trim_start)
    
    if output_video is None:
        output_video = input_video
    
    # 如果输出文件与输入文件相同，先备份
    if output_video == input_video:
        backup_path = input_video.replace('.mp4', '_with_ads.mp4')
        os.rename(input_video, backup_path)
        input_video = backup_path
    
    success = trim_video_segments(input_video, output_video, keep_segments)
    
    # 如果不需要剪裁或剪裁失败，恢复原始文件
    if not success and not os.path.exists(output_video):
        rprint("[yellow]⚠️ 视频无需剪裁或剪裁失败，恢复原始文件[/yellow]")
        os.rename(input_video, output_video)
    
    return True


def remove_ad_segments_main():
    """广告片段移除主函数
    
    完整流程：分析字幕 -> 移除字幕中的广告
    视频剪裁由 step12/step13 在最终视频生成后调用
    
    Returns:
        None: 保持与其他步骤函数的一致性
    """
    config = get_ad_remove_config()
    
    if not config.get("enabled", False):
        rprint(Panel("⚠️ 广告移除功能未启用，跳过处理\n如需启用，请在 config.yaml 中设置 ad_remove.enabled: true", 
                    title="广告移除", border_style="yellow"))
        return None
    
    # 分析广告片段
    result = analyze_ad_segments()
    
    if result is None:
        return None
    
    # 从字幕中移除广告
    remove_ads_from_subtitles()
    
    rprint(Panel("✅ 广告片段分析完成！\n检测结果已保存，字幕文件已更新。\n视频剪裁将在最终视频生成后执行。", 
                title="广告移除", border_style="green"))
    
    return None


if __name__ == "__main__":
    remove_ad_segments_main()
