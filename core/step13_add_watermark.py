import os
import sys
import subprocess
import time
import json
from rich import print as rprint
from rich.panel import Panel

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.step7_merge_sub_to_vid import check_gpu_available
from core.config_utils import load_key, save_key

SUB_VIDEO = "output/output_sub.mp4"
DUB_VIDEO = "output/output_dub.mp4"

# 基准分辨率和字体大小（与字幕保持一致的缩放逻辑）
BASE_HEIGHT = 1080  # 基准高度为1080p
BASE_FONTSIZE = 17  # 基准字体大小（与ASS字幕FontSize=17对应）

def get_video_resolution(video_path):
    """
    获取视频的分辨率
    返回: (width, height) 或 None
    """
    try:
        cmd = [
            'ffprobe', '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height',
            '-of', 'json',
            video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            if 'streams' in data and len(data['streams']) > 0:
                stream = data['streams'][0]
                return int(stream['width']), int(stream['height'])
    except Exception as e:
        print(f"获取视频分辨率失败: {e}")
    return None

def calculate_adaptive_fontsize(video_height, base_fontsize=BASE_FONTSIZE):
    """
    根据视频高度计算自适应字体大小
    使用与ASS字幕相同的缩放逻辑：字体大小与视频高度成比例
    
    参数:
    - video_height: 视频高度（像素）
    - base_fontsize: 基准字体大小（在1080p下的大小）
    
    返回:
    - 自适应后的字体大小
    """
    # ASS字幕的FontSize是相对于脚本分辨率(PlayResY)缩放的
    # 这里模拟相同的行为：fontsize = base_fontsize * (video_height / BASE_HEIGHT)
    scale_factor = video_height / BASE_HEIGHT
    adaptive_fontsize = int(base_fontsize * scale_factor)
    # 设置最小字体大小，避免在极低分辨率下字体过小
    return max(adaptive_fontsize, 8)

def process_multiline_text(text, position, fontsize, duration=15):
    """
    处理多行文本，返回FFmpeg drawtext过滤器参数
    
    参数:
    - text: 水印文本
    - position: 水印位置
    - fontsize: 字体大小
    - duration: 显示持续时间（秒），默认15秒
    """
    lines = text.split('\n')
    filters = []
    
    for i, line in enumerate(lines):
        if not line.strip():  # 跳过空行
            continue
            
        # 使用JSON转义确保特殊字符被正确处理
        escaped_text = json.dumps(line, ensure_ascii=False)[1:-1]
        
        # 根据行号调整y坐标
        if position == "topleft":
            y_pos = f"10+{i}*({fontsize}*1.5)"
            x_pos = "10"
        elif position == "topright":
            y_pos = f"10+{i}*({fontsize}*1.5)"
            x_pos = "w-text_w-10"
        elif position == "topcenter":
            # 置顶居中：计算多行文本的总高度和起始位置
            y_pos = f"10+{i}*({fontsize}*1.5)"
            x_pos = "(w-text_w)/2"
        elif position == "bottomleft":
            y_pos = f"h-text_h*{len(lines)-i}-10"
            x_pos = "10"
        elif position == "bottomright":
            y_pos = f"h-text_h*{len(lines)-i}-10"
            x_pos = "w-text_w-10"
        else:  # center
            y_pos = f"(h-text_h*{len(lines)})/2+{i}*text_h"
            x_pos = "(w-text_w)/2"
        
        # 添加时间控制：仅在0-duration秒显示
        time_control = f":enable='between(t,0,{duration})'"
        filters.append(f"drawtext=text='{escaped_text}':x={x_pos}:y={y_pos}{time_control}")
    
    return filters

def add_watermark_to_video(input_video, output_video, watermark_text, position="topcenter", 
                          fontsize=17, font_color="white", opacity=1.0, duration=15,
                          outline_color="black", outline_width=1):
    """
    为视频添加多行文本水印，样式与字幕一致
    
    参数:
    - input_video: 输入视频路径
    - output_video: 输出视频路径
    - watermark_text: 水印文本内容（可包含换行符）
    - position: 水印位置 (topleft, topright, topcenter, bottomleft, bottomright, center)
    - fontsize: 基准字体大小（在1080p下的大小，默认17与ASS字幕一致）
    - font_color: 字体颜色（默认white）
    - opacity: 不透明度 (0-1)
    - duration: 显示时长（秒，默认15秒）
    - outline_color: 描边颜色（默认black）
    - outline_width: 描边宽度（默认1）
    
    注意: fontsize会根据视频分辨率自动缩放，保持与字幕相同的视觉比例
    """
    # 确保输出目录存在
    os.makedirs(os.path.dirname(output_video), exist_ok=True)
    
    # 获取视频分辨率并计算自适应字体大小
    resolution = get_video_resolution(input_video)
    if resolution:
        video_width, video_height = resolution
        adaptive_fontsize = calculate_adaptive_fontsize(video_height, fontsize)
        rprint(f"[cyan]视频分辨率: {video_width}x{video_height}, 基准字体: {fontsize}, 自适应字体: {adaptive_fontsize}[/cyan]")
    else:
        # 如果获取分辨率失败，使用默认基准值（假设1080p）
        adaptive_fontsize = fontsize
        rprint(f"[yellow]无法获取视频分辨率，使用默认字体大小: {fontsize}[/yellow]")
    
    # 处理多行文本，生成drawtext过滤器（使用自适应字体大小）
    filters = process_multiline_text(watermark_text, position, adaptive_fontsize, duration)
    
    # 为每个过滤器添加通用属性（类似字幕样式）
    # 添加字体、颜色、不透明度、描边等属性（使用自适应字体大小）
    enhanced_filters = []
    for f in filters:
        enhanced_filter = (
            f"{f}"
            f":fontsize={adaptive_fontsize}"
            f":fontcolor={font_color}@{opacity}"
            f":borderw={outline_width}"
            f":bordercolor={outline_color}"
            f":box=0"  # 不使用背景框
        )
        enhanced_filters.append(enhanced_filter)
    
    # 组合所有过滤器
    filter_complex = ','.join(enhanced_filters)
    
    # 构建FFmpeg命令
    ffmpeg_cmd = [
        'ffmpeg',
        '-i', input_video,
        '-vf', filter_complex,
        '-codec:a', 'copy',
        '-y'
    ]

    # 检测GPU可用性
    gpu_available = check_gpu_available()
    if gpu_available:
        rprint("[bold green]NVIDIA GPU编码器已检测到，将使用GPU加速。[/bold green]")
        ffmpeg_cmd.extend(['-c:v', 'h264_nvenc'])
    else:
        rprint("[bold yellow]未检测到NVIDIA GPU编码器，将使用CPU。[/bold yellow]")
    
    ffmpeg_cmd.append(output_video)
    
    # 执行命令
    print(f"🎬 开始添加水印到视频：{input_video} → {output_video}")
    print(f"水印内容:\n{watermark_text}")
    print(f"显示时长: {duration}秒")
    print(f"FFmpeg滤镜: {filter_complex}")
    
    # 打印完整命令便于调试
    print("完整命令:", " ".join(ffmpeg_cmd))
    
    start_time = time.time()
    process = subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    try:
        _, stderr = process.communicate()
        stderr_text = stderr.decode('utf-8', errors='ignore')
        if process.returncode == 0:
            print(f"\n✅ 完成！耗时: {time.time() - start_time:.2f} 秒")
            rprint(Panel.fit(f"[bold green]🎉 水印添加成功！输出文件: {output_video}[/bold green]"))
            
            # 保存当前配置到config.yaml
            save_watermark_config(watermark_text, position, fontsize, font_color, opacity, duration)
            return True
        else:
            print(f"\n❌ FFmpeg执行错误: {stderr_text}")
            return False
    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        if process.poll() is None:
            process.kill()
        return False

def save_watermark_config(text, position, fontsize, font_color, opacity, duration=15):
    """保存水印配置到config.yaml"""
    save_key('watermark.text', text)
    save_key('watermark.position', position)
    save_key('watermark.fontsize', fontsize)
    save_key('watermark.font_color', font_color.lstrip('#'))
    save_key('watermark.opacity', opacity)
    save_key('watermark.duration', duration)

def load_watermark_config():
    """从config.yaml加载水印配置"""
    return {
        'text': load_key('watermark.text', 'VideoLingo'),
        'position': load_key('watermark.position', 'topcenter'),
        'fontsize': load_key('watermark.fontsize', 17),
        'font_color': load_key('watermark.font_color', 'white'),
        'opacity': load_key('watermark.opacity', 1.0),
        'duration': load_key('watermark.duration', 15)
    }

def watermark_main(watermark_text, position="topcenter", fontsize=17, 
                  font_color="white", opacity=1.0, duration=15):
    """
    主要水印处理函数，检测并处理所有可用的视频文件
    
    参数:
    - watermark_text: 水印文本内容（可包含换行符）
    - position: 水印位置（默认topcenter - 置顶居中）
    - fontsize: 字体大小（默认17，与字幕一致）
    - font_color: 字体颜色（默认white）
    - opacity: 不透明度（默认1.0，完全不透明）
    - duration: 显示时长（默认15秒）
    
    返回:
    - 成功处理的视频路径列表或None
    """
    processed_videos = []
    errors = []
    
    # 检查并处理配音视频
    if os.path.exists(DUB_VIDEO):
        try:
            output_video = "output/中文配音.mp4"
            if add_watermark_to_video(
                DUB_VIDEO, 
                output_video, 
                watermark_text, 
                position, 
                fontsize, 
                font_color, 
                opacity,
                duration
            ):
                processed_videos.append(output_video)
            else:
                errors.append(f"配音视频水印添加失败: {DUB_VIDEO}")
        except Exception as e:
            errors.append(f"配音视频处理异常: {str(e)}")
            
    # 检查并处理字幕视频
    if os.path.exists(SUB_VIDEO):
        try:
            output_video = "output/英文原声.mp4"
            if add_watermark_to_video(
                SUB_VIDEO, 
                output_video, 
                watermark_text, 
                position, 
                fontsize, 
                font_color, 
                opacity,
                duration
            ):
                processed_videos.append(output_video)
            else:
                errors.append(f"字幕视频水印添加失败: {SUB_VIDEO}")
        except Exception as e:
            errors.append(f"字幕视频处理异常: {str(e)}")
    
    # 输出结果
    if processed_videos:
        rprint(f"[bold green]✅ 成功处理了 {len(processed_videos)} 个视频文件[/bold green]")
        for video in processed_videos:
            rprint(f"[green]   - {video}[/green]")
    
    if errors:
        rprint("[bold yellow]⚠️ 部分处理存在问题:[/bold yellow]")
        for error in errors:
            rprint(f"[yellow]   - {error}[/yellow]")
    
    if not processed_videos:
        if not os.path.exists(DUB_VIDEO) and not os.path.exists(SUB_VIDEO):
            rprint("[bold red]错误: 未找到可用的视频文件。请先完成字幕或配音处理。[/bold red]")
        else:
            rprint("[bold red]错误: 所有视频文件处理失败。[/bold red]")
        return None
        
    return processed_videos

if __name__ == "__main__":
    # 命令行测试
    watermark_main("VideoLingo水印测试\n第二行\n第三行")