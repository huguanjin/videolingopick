import os, subprocess, time
from core._1_ytdlp import find_video_files
import cv2
import numpy as np
import platform
from core.utils import *

SRC_FONT_SIZE = 15
TRANS_FONT_SIZE = 17
FONT_NAME = 'Arial'
TRANS_FONT_NAME = 'Arial'

# Linux need to install google noto fonts: apt-get install fonts-noto
if platform.system() == 'Linux':
    FONT_NAME = 'NotoSansCJK-Regular'
    TRANS_FONT_NAME = 'NotoSansCJK-Regular'
# Mac OS has different font names
elif platform.system() == 'Darwin':
    FONT_NAME = 'Arial Unicode MS'
    TRANS_FONT_NAME = 'Arial Unicode MS'

SRC_FONT_COLOR = '&HFFFFFF'
SRC_OUTLINE_COLOR = '&H000000'
SRC_OUTLINE_WIDTH = 1
SRC_SHADOW_COLOR = '&H80000000'
TRANS_FONT_COLOR = '&H00FFFF'
TRANS_OUTLINE_COLOR = '&H000000'
TRANS_OUTLINE_WIDTH = 1 
TRANS_BACK_COLOR = '&H33000000'

OUTPUT_DIR = "output"
OUTPUT_VIDEO = f"{OUTPUT_DIR}/output_sub.mp4"
SRC_SRT = f"{OUTPUT_DIR}/src.srt"
TRANS_SRT = f"{OUTPUT_DIR}/trans.srt"
    
def check_gpu_available():
    try:
        result = subprocess.run(['ffmpeg', '-encoders'], capture_output=True, text=True)
        return 'h264_nvenc' in result.stdout
    except:
        return False

def merge_subtitles_to_video():
    video_file = find_video_files()
    os.makedirs(os.path.dirname(OUTPUT_VIDEO), exist_ok=True)

    # Check resolution
    if not load_key("burn_subtitles"):
        rprint("[bold yellow]Warning: A 0-second black video will be generated as a placeholder as subtitles are not burned in.[/bold yellow]")

        # Create a black frame
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, 1, (1920, 1080))
        out.write(frame)
        out.release()

        rprint("[bold green]Placeholder video has been generated.[/bold green]")
        return

    if not os.path.exists(SRC_SRT) or not os.path.exists(TRANS_SRT):
        rprint("Subtitle files not found in the 'output' directory.")
        exit(1)

    video = cv2.VideoCapture(video_file)
    TARGET_WIDTH = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
    TARGET_HEIGHT = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
    video.release()
    rprint(f"[bold green]Video resolution: {TARGET_WIDTH}x{TARGET_HEIGHT}[/bold green]")
    
    # 尝试标准方法，如果失败则使用备用方法
    try:
        _merge_subtitles_standard(video_file, TARGET_WIDTH, TARGET_HEIGHT)
    except Exception as e:
        rprint(f"[yellow]Standard subtitle merge failed: {e}")
        rprint("[yellow]Trying alternative method...")
        _merge_subtitles_alternative(video_file, TARGET_WIDTH, TARGET_HEIGHT)

def _merge_subtitles_standard(video_file, TARGET_WIDTH, TARGET_HEIGHT):
    """标准的字幕合并方法"""
    ffmpeg_cmd = [
        'ffmpeg', '-i', video_file,
        '-vf', (
            f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=decrease,"
            f"pad={TARGET_WIDTH}:{TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2,"
            f"subtitles={SRC_SRT}:force_style='FontSize={SRC_FONT_SIZE},FontName={FONT_NAME}," 
            f"PrimaryColour={SRC_FONT_COLOR},OutlineColour={SRC_OUTLINE_COLOR},OutlineWidth={SRC_OUTLINE_WIDTH},"
            f"ShadowColour={SRC_SHADOW_COLOR},BorderStyle=1',"
            f"subtitles={TRANS_SRT}:force_style='FontSize={TRANS_FONT_SIZE},FontName={TRANS_FONT_NAME},"
            f"PrimaryColour={TRANS_FONT_COLOR},OutlineColour={TRANS_OUTLINE_COLOR},OutlineWidth={TRANS_OUTLINE_WIDTH},"
            f"BackColour={TRANS_BACK_COLOR},Alignment=2,MarginV=27,BorderStyle=4'"
        ),
        # 添加错误容忍和字幕渲染优化选项
        '-ignore_unknown', '-avoid_negative_ts', 'make_zero',
        '-fflags', '+genpts+discardcorrupt',
        '-max_muxing_queue_size', '9999',
    ]

    ffmpeg_gpu = load_key("ffmpeg_gpu")
    if ffmpeg_gpu:
        rprint("[bold green]Using GPU acceleration.[/bold green]")
        ffmpeg_cmd.extend(['-c:v', 'h264_nvenc'])
    ffmpeg_cmd.extend(['-y', OUTPUT_VIDEO])

    rprint("🎬 Start merging subtitles to video (standard method)...")
    start_time = time.time()
    
    process = subprocess.Popen(ffmpeg_cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    stdout, stderr = process.communicate()
    
    if process.returncode != 0:
        raise Exception(f"FFmpeg error: {stderr}")
    
    rprint(f"✅ Done! Time taken: {time.time() - start_time:.2f} seconds")

def _merge_subtitles_alternative(video_file, TARGET_WIDTH, TARGET_HEIGHT):
    """备用的字幕合并方法，使用更简单的处理方式"""
    rprint("[yellow]Using alternative subtitle merge method...")
    
    # 使用更简单的字幕滤镜，避免libass的Unicode问题
    ffmpeg_cmd = [
        'ffmpeg', '-i', video_file,
        '-vf', f'subtitles={TRANS_SRT}:force_style=FontSize={TRANS_FONT_SIZE}',
        '-c:a', 'copy',
        '-avoid_negative_ts', 'make_zero',
        '-max_muxing_queue_size', '4096',
        '-y', OUTPUT_VIDEO
    ]

    start_time = time.time()
    process = subprocess.Popen(ffmpeg_cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    
    try:
        stdout, stderr = process.communicate(timeout=1800)  # 30 分钟超时
        if process.returncode == 0:
            rprint(f"✅ Alternative method succeeded! Time taken: {time.time() - start_time:.2f} seconds")
            rprint("[yellow]Note: Only translated subtitles were embedded due to compatibility issues[/yellow]")
        else:
            raise Exception(f"Alternative FFmpeg error: {stderr}")
    except subprocess.TimeoutExpired:
        process.kill()
        raise Exception("FFmpeg process timed out")

if __name__ == "__main__":
    merge_subtitles_to_video()