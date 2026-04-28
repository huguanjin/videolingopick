import os,sys
import glob
import re
import subprocess
from core.utils import *

# 确保 Deno 在 PATH 中（用于 yt-dlp 的 EJS 功能）
deno_path = os.path.join(os.path.expanduser("~"), ".deno", "bin")
if deno_path not in os.environ.get("PATH", ""):
    os.environ["PATH"] = deno_path + os.pathsep + os.environ.get("PATH", "")

# 确保导入必要的函数
try:
    from core.config_utils import load_key
    from rich import print as rprint
except ImportError:
    # 如果导入失败，提供后备函数
    def load_key(key, default=None):
        return default
    def rprint(text):
        print(text)

def sanitize_filename(filename):
    # Remove or replace illegal characters (使用与cleanup模块相同的严格标准)
    invalid_chars = '<>:"/\\|?*,+()[]{}^&%$#@!~`'
    for char in invalid_chars:
        filename = filename.replace(char, '_')
    
    # 清理连续的下划线和空格
    filename = re.sub(r'[_\s]+', '_', filename)
    
    # Ensure filename doesn't start or end with a dot, space, or underscore
    filename = filename.strip('._  ')
    
    # Use default name if filename is empty
    return filename if filename else 'video'

def update_ytdlp():
    # 暂时跳过更新，直接使用已安装的版本避免权限问题
    rprint("[yellow]Skipping yt-dlp update, using existing version[/yellow]")
    
    from yt_dlp import YoutubeDL
    return YoutubeDL

def download_video_ytdlp(url, save_path='output', resolution='best'):
    os.makedirs(save_path, exist_ok=True)
    
    # Get YoutubeDL class
    YoutubeDL = update_ytdlp()
    
    # 首先获取视频信息，包含原始标题
    video_info = None
    original_title = None
    try:
        info_opts = {'quiet': True, 'remote_components': ['ejs:github']}
        # 提取信息时也需要传入 cookies，否则 YouTube 会要求人机验证
        cookies_path = load_key("youtube.cookies_path", "")
        if cookies_path and os.path.exists(cookies_path):
            info_opts["cookiefile"] = str(cookies_path)
        with YoutubeDL(info_opts) as ydl:
            video_info = ydl.extract_info(url, download=False)
            original_title = video_info.get('title', 'Unknown Video')
            rprint(f"[cyan]Original video title: {original_title}[/cyan]")
    except Exception as e:
        rprint(f"[yellow]Warning: Could not extract video info: {e}[/yellow]")
        original_title = "Unknown Video"
    
    # 使用更兼容的格式选择策略，降级处理
    format_options = []
    if resolution == 'best':
        format_options = [
            'best[ext=mp4]',
            'bestvideo[ext=mp4]+bestaudio[ext=m4a]',
            'best[ext=webm]',  # 备选webm格式
            'bestvideo+bestaudio',
            'best',
            'worst'  # 最后降级到最差质量
        ]
    else:
        format_options = [
            f'best[height<={resolution}][ext=mp4]',
            f'bestvideo[height<={resolution}][ext=mp4]+bestaudio[ext=m4a]',
            f'best[height<={resolution}][ext=webm]',
            f'bestvideo[height<={resolution}]+bestaudio',
            f'best[height<={resolution}]',
            'best',
            'worst'
        ]
    
    ydl_opts = {
        'format': '/'.join(format_options),  # 使用降级策略
        'outtmpl': f'{save_path}/%(title)s.%(ext)s',
        'noplaylist': True,
        'writethumbnail': True,
        'postprocessors': [{'key': 'FFmpegThumbnailsConvertor', 'format': 'jpg'}],
        'ignoreerrors': True,
        'no_warnings': False,
        'extractor_retries': 3,  # 重试次数
        'fragment_retries': 3,
        'http_chunk_size': 10485760,  # 10MB chunks
        'retries': 3,
        # 启用远程 EJS 组件来解决 YouTube JS 签名挑战（2024/2025+ 必需）
        'remote_components': ['ejs:github'],
    }

    # 添加反反爬虫headers
    ydl_opts.update({
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
        'referer': 'https://www.youtube.com/',
        'accept-language': 'en-US,en;q=0.9',
    })

    # Read Youtube Cookie File or use browser cookies
    cookies_path = load_key("youtube.cookies_path", "")
    if cookies_path and os.path.exists(cookies_path):
        ydl_opts["cookiefile"] = str(cookies_path)
        rprint(f"[cyan]Using cookies file: {cookies_path}[/cyan]")
    else:
        # 尝试从浏览器自动获取cookies
        # 优先Edge（Windows上不会锁定），然后Firefox，最后Chrome（需要关闭浏览器）
        browsers_to_try = ['edge', 'firefox', 'chrome', 'brave', 'opera', 'chromium']
        browser_found = False
        for browser in browsers_to_try:
            try:
                ydl_opts['cookiesfrombrowser'] = (browser,)
                rprint(f"[cyan]Trying to use cookies from browser: {browser}[/cyan]")
                browser_found = True
                break
            except Exception:
                continue
        
        if not browser_found:
            rprint("[yellow]⚠️ No browser cookies available. YouTube may require authentication.[/yellow]")
            rprint("[yellow]Tip: Login to YouTube in Edge/Firefox/Chrome, then retry.[/yellow]")

    try:
        with YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as download_error:
        # 如果下载失败，尝试更简单的格式
        rprint(f"[yellow]Download failed with error: {download_error}")
        rprint("[yellow]Trying with simplified format...")
        
        simple_opts = ydl_opts.copy()
        simple_opts['format'] = 'worst'  # 降级到最低质量
        simple_opts['writesubtitles'] = False
        simple_opts['writethumbnail'] = False
        simple_opts['postprocessors'] = []
        
        try:
            with YoutubeDL(simple_opts) as ydl:
                ydl.download([url])
            rprint("[green]Download succeeded with simplified format")
        except Exception as final_error:
            rprint(f"[red]Final download attempt failed: {final_error}")
            raise final_error
    
    # 保存真正的原始标题映射（不依赖下载后的文件名）
    if original_title and original_title != "Unknown Video":
        import datetime
        mapping_file = os.path.join(save_path, 'original_filenames.txt')
        
        # 如果文件已存在，追加内容；否则创建新文件
        mode = 'a' if os.path.exists(mapping_file) else 'w'
        with open(mapping_file, mode, encoding='utf-8') as f:
            if mode == 'w':
                f.write("YouTube下载文件名映射记录 - 真正的原始标题\n")
                f.write("=" * 60 + "\n")
            
            f.write(f"\n下载时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"下载URL: {url}\n")
            f.write(f"保存路径: {save_path}\n")
            f.write(f"真正的原始标题: {original_title}\n")
            f.write("-" * 60 + "\n")
            
            # 记录实际下载的文件与原始标题的映射
            rprint(f"[cyan]Mapping downloaded files to original title...[/cyan]")
            
    # Check and rename files after download (保持文件名清理功能)
    downloaded_files = []
    for file in os.listdir(save_path):
        if os.path.isfile(os.path.join(save_path, file)) and not file.endswith('.txt'):
            filename, ext = os.path.splitext(file)
            new_filename = sanitize_filename(filename)
            
            # 记录文件映射到原始标题
            if original_title and original_title != "Unknown Video":
                with open(mapping_file, 'a', encoding='utf-8') as f:
                    f.write(f"下载文件: {file} -> 原始标题: {original_title}\n")
            
            # 重命名文件（如果需要）
            if new_filename != filename:
                os.rename(os.path.join(save_path, file), os.path.join(save_path, new_filename + ext))
                downloaded_files.append(new_filename + ext)
            else:
                downloaded_files.append(file)
    
    if original_title and original_title != "Unknown Video":
        with open(mapping_file, 'a', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
        rprint(f"[green]Original title mapping saved to: {mapping_file}[/green]")

def find_video_files(save_path='output'):
    video_files = [file for file in glob.glob(save_path + "/*") if os.path.splitext(file)[1][1:].lower() in load_key("allowed_video_formats")]
    # change \\ to /, this happen on windows
    if sys.platform.startswith('win'):
        video_files = [file.replace("\\", "/") for file in video_files]
    video_files = [file for file in video_files if not file.startswith("output/output")]
    if len(video_files) != 1:
        raise ValueError(f"Number of videos found {len(video_files)} is not unique. Please check.")
    return video_files[0]

if __name__ == '__main__':
    # Example usage
    url = input('Please enter the URL of the video you want to download: ')
    resolution = input('Please enter the desired resolution (360/480/720/1080/best, default best): ')
    resolution = resolution if resolution else 'best'
    download_video_ytdlp(url, resolution=resolution)
    print(f"🎥 Video has been downloaded to {find_video_files()}")
