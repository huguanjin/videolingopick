"""
YouTube Cookies 导出工具
========================
用于导出浏览器中的YouTube cookies到文件，解决下载时的验证问题。

使用方法：
1. 确保已在浏览器中登录YouTube
2. 关闭对应的浏览器（Chrome需要完全关闭）
3. 运行此脚本
4. cookies将保存到 cookies/youtube_cookies.txt
"""

import os
import sys
import subprocess
import webbrowser
import re

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

def is_process_running(process_name):
    """检查进程是否在运行"""
    try:
        result = subprocess.run(
            ['tasklist', '/FI', f'IMAGENAME eq {process_name}'],
            capture_output=True, text=True
        )
        return process_name.lower() in result.stdout.lower()
    except:
        return False

def kill_chrome():
    """关闭Chrome浏览器"""
    try:
        subprocess.run(['taskkill', '/F', '/IM', 'chrome.exe'], 
                      capture_output=True, timeout=10)
        import time
        time.sleep(3)
        return True
    except:
        return False

def update_config_cookies_path(cookies_file):
    """更新config.yaml中的cookies路径"""
    try:
        config_path = os.path.join(project_root, 'config.yaml')
        with open(config_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 标准化路径
        normalized_path = cookies_file.replace('\\', '/')
        new_content = re.sub(
            r"(youtube:\s*\n\s*cookies_path:\s*)('[^']*'|\"[^\"]*\")",
            f"\\1'{normalized_path}'",
            content
        )
        
        if new_content != content:
            with open(config_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            return True
        return False
    except Exception as e:
        print(f"更新config失败: {e}")
        return False

def rprint(text):
    """打印函数，支持rich格式或普通格式"""
    try:
        from rich import print as rich_print
        rich_print(text)
    except ImportError:
        # 简单去除rich标签
        clean = re.sub(r'\[/?[^\]]+\]', '', text)
        print(clean)

def show_manual_export_guide():
    """显示手动导出cookies的指南"""
    cookies_dir = os.path.join(project_root, 'cookies')
    os.makedirs(cookies_dir, exist_ok=True)
    cookies_file = os.path.join(cookies_dir, 'youtube_cookies.txt')
    
    print()
    print("=" * 60)
    print("📋 手动导出YouTube Cookies指南")
    print("=" * 60)
    print()
    print("由于Windows的DPAPI加密限制，需要使用浏览器扩展手动导出cookies。")
    print()
    print("[步骤1] 安装浏览器扩展")
    print("  Chrome用户安装: 'Get cookies.txt LOCALLY'")
    print("  扩展链接: https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc")
    print()
    print("[步骤2] 导出Cookies")
    print("  1. 打开 https://www.youtube.com 并确保已登录")
    print("  2. 点击扩展图标")
    print("  3. 点击 'Export' 或 '导出'")
    print(f"  4. 保存文件到: {cookies_file}")
    print()
    print("[步骤3] 配置路径")
    print("  cookies文件保存后，脚本会自动更新config.yaml")
    print()
    print("=" * 60)
    
    # 询问是否打开扩展安装页面
    print()
    choice = input("是否打开Chrome扩展安装页面? (Y/N): ").strip().upper()
    if choice == 'Y':
        webbrowser.open('https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc')
        print("\n[提示] 安装扩展后，访问youtube.com，点击扩展图标导出cookies")
    
    print()
    print(f"请将cookies文件保存为:")
    print(f"  {cookies_file}")
    print()
    
    # 等待用户保存文件
    input("保存cookies文件后，按回车键继续...")
    
    if os.path.exists(cookies_file) and os.path.getsize(cookies_file) > 100:
        rprint("\n[green]✅ 检测到cookies文件！[/green]")
        if update_config_cookies_path(cookies_file):
            rprint("[green]✅ 已自动更新config.yaml！[/green]")
        rprint("\n[cyan]现在可以重新运行下载任务了！[/cyan]")
        return True
    else:
        rprint("\n[yellow]⚠️ 未检测到有效的cookies文件[/yellow]")
        rprint(f"[yellow]请确保文件保存到: {cookies_file}[/yellow]")
        return False

def export_cookies():
    """导出YouTube cookies到文件"""
    # 创建cookies目录
    cookies_dir = os.path.join(project_root, 'cookies')
    os.makedirs(cookies_dir, exist_ok=True)
    cookies_file = os.path.join(cookies_dir, 'youtube_cookies.txt')
    
    # 检查是否已存在有效的cookies文件
    if os.path.exists(cookies_file) and os.path.getsize(cookies_file) > 100:
        rprint(f"[green]✅ 已存在cookies文件: {cookies_file}[/green]")
        choice = input("是否重新导出? (Y/N): ").strip().upper()
        if choice != 'Y':
            if update_config_cookies_path(cookies_file):
                rprint("[green]✅ 已更新config.yaml！[/green]")
            return True
    
    print()
    print("=" * 60)
    print("YouTube Cookies 导出工具")
    print("=" * 60)
    print()
    print("此工具会从浏览器导出YouTube cookies，用于下载视频时的身份验证。")
    print()
    print("⚠️ 重要提示：")
    print("• Chrome用户：请先完全关闭Chrome浏览器再运行")
    print("• Edge用户：通常无需关闭浏览器")
    print("• Firefox用户：通常无需关闭浏览器")
    print()
    
    # 检查Chrome是否在运行
    if is_process_running('chrome.exe'):
        rprint("[yellow]⚠️ 检测到Chrome正在运行！[/yellow]")
        rprint("[yellow]Chrome运行时无法读取cookies数据库。[/yellow]")
        print()
        
        choice = input("是否自动关闭Chrome以导出cookies? (Y/N): ").strip().upper()
        if choice == 'Y':
            print("正在关闭Chrome...")
            if kill_chrome():
                rprint("[green]✅ Chrome已关闭[/green]")
            else:
                rprint("[red]关闭Chrome失败，请手动关闭后重试[/red]")
    
    # 浏览器优先级
    browsers = [
        ('chrome', 'Google Chrome'),
        ('edge', 'Microsoft Edge'),
        ('firefox', 'Firefox'),
        ('brave', 'Brave'),
        ('opera', 'Opera'),
    ]
    
    rprint("\n[cyan]正在尝试自动导出...[/cyan]\n")
    
    success = False
    dpapi_error = False
    
    for browser_id, browser_name in browsers:
        print(f"尝试从 {browser_name} 导出...")
        
        try:
            # 使用yt-dlp导出cookies
            cmd = [
                sys.executable, '-m', 'yt_dlp',
                '--cookies-from-browser', browser_id,
                '--cookies', cookies_file,
                '--skip-download',
                '--no-warnings',
                'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60
            )
            
            # 检查DPAPI错误
            if 'DPAPI' in result.stderr or 'decrypt' in result.stderr.lower() or 'NoneType' in result.stderr:
                rprint(f"[yellow]⚠️ {browser_name} DPAPI解密失败（Windows加密限制）[/yellow]")
                dpapi_error = True
                continue
            
            # 检查cookies文件是否创建成功
            if os.path.exists(cookies_file) and os.path.getsize(cookies_file) > 100:
                rprint(f"[green]✅ 成功从 {browser_name} 导出cookies！[/green]")
                success = True
                break
            else:
                if 'Could not copy' in result.stderr:
                    rprint(f"[yellow]⚠️ {browser_name} 数据库被锁定[/yellow]")
                else:
                    rprint(f"[yellow]⚠️ {browser_name} 导出失败[/yellow]")
                    
        except subprocess.TimeoutExpired:
            rprint(f"[yellow]⚠️ {browser_name} 超时[/yellow]")
        except Exception as e:
            rprint(f"[yellow]⚠️ {browser_name} 错误: {e}[/yellow]")
    
    if success:
        rprint(f"\n[green]🎉 Cookies已保存到: {cookies_file}[/green]")
        if update_config_cookies_path(cookies_file):
            rprint("[green]✅ 已自动更新config.yaml！[/green]")
        rprint("\n[cyan]现在可以重新运行下载任务了！[/cyan]")
        return True
    else:
        rprint("\n[red]❌ 自动导出失败[/red]")
        
        if dpapi_error:
            rprint("\n[yellow]检测到Windows DPAPI加密问题，需要手动导出cookies[/yellow]")
        
        print()
        choice = input("是否查看手动导出指南? (Y/N): ").strip().upper()
        if choice == 'Y':
            return show_manual_export_guide()
        
        return False


if __name__ == '__main__':
    print()
    export_cookies()
    print()
    input("按回车键退出...")
