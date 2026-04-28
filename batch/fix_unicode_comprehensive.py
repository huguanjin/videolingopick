#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VideoLingo批处理Unicode编码修复脚本
修复中文字符被转义为Unicode格式的问题
"""

import json
import os
import sys
import glob
from rich.console import Console
from rich.panel import Panel

console = Console()

def fix_unicode_in_json_file(file_path):
    """修复JSON文件中的Unicode转义"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if '\\u' in content:
            # 解析JSON并重新保存
            data = json.loads(content)
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        return False
    except Exception as e:
        console.print(f"[red]修复JSON文件失败 {file_path}: {e}[/red]")
        return False

def fix_unicode_in_srt_file(file_path):
    """修复SRT文件中的Unicode转义"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if '\\u' in content:
            # 直接解码Unicode转义序列
            decoded_content = content.encode().decode('unicode_escape')
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(decoded_content)
            return True
        return False
    except Exception as e:
        console.print(f"[red]修复SRT文件失败 {file_path}: {e}[/red]")
        return False

def fix_unicode_in_txt_file(file_path):
    """修复TXT文件中的Unicode转义"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if '\\u' in content:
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
                    fixed_lines.append(line)  # 保持原样如果解码失败
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(fixed_lines))
            return True
        return False
    except Exception as e:
        console.print(f"[red]修复TXT文件失败 {file_path}: {e}[/red]")
        return False

def find_and_fix_files():
    """查找并修复所有可能包含Unicode转义的文件"""
    # 切换到项目根目录
    project_root = os.path.dirname(os.path.abspath(__file__))
    if project_root.endswith('batch'):
        project_root = os.path.dirname(project_root)
    os.chdir(project_root)
    
    console.print(Panel(f"[bold blue]开始修复Unicode编码问题[/bold blue]\n工作目录: {project_root}", 
                       title="Unicode修复工具"))
    
    fixed_count = 0
    checked_count = 0
    
    # 修复patterns
    file_patterns = [
        # 输出目录文件
        'output/*.json',
        'output/*.srt',
        'output/*.txt',
        'output/*/*.json',
        'output/*/*.srt',
        'output/*/*.txt',
        
        # 批处理输出文件
        'batch/output/**/*.json',
        'batch/output/**/*.srt',
        'batch/output/**/*.txt',
        
        # 临时文件
        'log/*.json',
        'log/*.txt',
        
        # 其他可能的位置
        'tmp/*.json',
        'tmp/*.srt',
        'tmp/*.txt'
    ]
    
    for pattern in file_patterns:
        files = glob.glob(pattern, recursive=True)
        for file_path in files:
            if os.path.isfile(file_path):
                checked_count += 1
                console.print(f"[dim]检查: {file_path}[/dim]")
                
                fixed = False
                if file_path.endswith('.json'):
                    fixed = fix_unicode_in_json_file(file_path)
                elif file_path.endswith('.srt'):
                    fixed = fix_unicode_in_srt_file(file_path)
                elif file_path.endswith('.txt'):
                    fixed = fix_unicode_in_txt_file(file_path)
                
                if fixed:
                    fixed_count += 1
                    console.print(f"[green]✅ 已修复: {file_path}[/green]")
    
    return checked_count, fixed_count

def verify_core_modules():
    """验证核心模块是否已修复Unicode问题"""
    console.print(Panel("[bold blue]验证核心模块修复状态[/bold blue]", title="验证"))
    
    # 检查关键文件
    key_files = [
        'core/prompts.py',
        'core/_4_2_translate.py',
        'core/_6_gen_sub.py'
    ]
    
    issues = []
    
    for file_path in key_files:
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 检查是否有json.dumps但没有ensure_ascii=False
            if 'json.dumps(' in content:
                lines = content.split('\n')
                for i, line in enumerate(lines):
                    if 'json.dumps(' in line and 'ensure_ascii=False' not in line:
                        issues.append(f"{file_path}:{i+1} - {line.strip()}")
    
    if issues:
        console.print("[yellow]⚠️ 发现可能的Unicode编码问题:[/yellow]")
        for issue in issues:
            console.print(f"[yellow]  {issue}[/yellow]")
    else:
        console.print("[green]✅ 核心模块Unicode处理正确[/green]")
    
    return len(issues) == 0

def main():
    """主函数"""
    console.print(Panel(        "[bold green]VideoLingo批处理Unicode修复工具[/bold green]\n"
        "这个工具将修复中文字符被转义为Unicode格式的问题",
        title="Unicode修复"
    ))
    
    # 1. 修复已存在的文件
    checked_count, fixed_count = find_and_fix_files()
    
    # 2. 验证核心模块
    core_ok = verify_core_modules()
    
    # 3. 显示结果
    console.print(Panel(
        f"[bold green]修复完成![/bold green]\n"
        f"检查文件数: {checked_count}\n"
        f"修复文件数: {fixed_count}\n"
        f"核心模块状态: {'✅ 正常' if core_ok else '⚠️ 需要手动检查'}",
        title="修复结果"
    ))
    
    if fixed_count > 0:
        console.print(f"[green]✅ 成功修复了 {fixed_count} 个文件的Unicode编码问题[/green]")
    
    if not core_ok:
        console.print("[yellow]⚠️ 请检查上述文件中的json.dumps调用，确保使用ensure_ascii=False参数[/yellow]")
    
    console.print("\n[bold blue]修复完成！现在可以重新运行批处理任务。[/bold blue]")

if __name__ == "__main__":
    main()
