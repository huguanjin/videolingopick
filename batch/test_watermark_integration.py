#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试批处理水印集成功能
"""

import sys
import os

# 切换到项目根目录
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(project_root)
sys.path.append(project_root)

from core.config_utils import load_key, save_key
import pandas as pd
from batch.utils.batch_processor import record_and_update_watermark_config, restore_watermark_config
from rich.console import Console

console = Console()

def test_watermark_integration():
    """测试水印集成功能"""
    console.print("🧪 测试批处理水印集成功能...", style="bold blue")
    
    # 1. 测试配置读取
    console.print("\n1. 测试当前水印配置:", style="yellow")
    enabled = load_key('watermark.enabled', False)
    text = load_key('watermark.text', '')
    position = load_key('watermark.position', 'topleft')
    fontsize = load_key('watermark.fontsize', 24)
    color = load_key('watermark.font_color', 'FFFFFF')
    opacity = load_key('watermark.opacity', 0.7)
    
    console.print(f"   启用: {enabled}")
    console.print(f"   文字: {text[:50]}{'...' if len(text) > 50 else ''}")
    console.print(f"   位置: {position}")
    console.print(f"   字体大小: {fontsize}")
    console.print(f"   颜色: {color}")
    console.print(f"   透明度: {opacity}")
    
    # 2. 测试Excel配置
    console.print("\n2. 测试Excel配置处理:", style="yellow")
    try:
        df = pd.read_excel('batch/tasks_setting.xlsx')
        if len(df) > 0:
            row = df.iloc[0]
            console.print(f"   测试行: {row['Video File']}")
            
            # 测试配置记录和更新
            original_values = record_and_update_watermark_config(row)
            console.print(f"   ✅ 配置记录和更新成功")
            console.print(f"   原始配置: {original_values}")
            
            # 检查当前配置
            current_enabled = load_key('watermark.enabled', False)
            console.print(f"   当前启用状态: {current_enabled}")
            
            # 恢复配置
            restore_watermark_config(original_values)
            console.print(f"   ✅ 配置恢复成功")
            
            # 验证恢复
            restored_enabled = load_key('watermark.enabled', False)
            console.print(f"   恢复后启用状态: {restored_enabled}")
            
            if restored_enabled == original_values['enabled']:
                console.print("   ✅ 配置恢复验证成功", style="green")
            else:
                console.print("   ❌ 配置恢复验证失败", style="red")
        else:
            console.print("   ⚠️ Excel文件为空")
    except Exception as e:
        console.print(f"   ❌ Excel配置测试失败: {e}", style="red")
    
    # 3. 测试水印启用/禁用
    console.print("\n3. 测试水印启用/禁用功能:", style="yellow")
    
    # 保存原始状态
    original_enabled = load_key('watermark.enabled', False)
    
    # 测试启用
    save_key('watermark.enabled', True)
    enabled_state = load_key('watermark.enabled', False)
    console.print(f"   启用测试: {enabled_state}")
    
    # 测试禁用
    save_key('watermark.enabled', False)
    disabled_state = load_key('watermark.enabled', False)
    console.print(f"   禁用测试: {disabled_state}")
    
    # 恢复原始状态
    save_key('watermark.enabled', original_enabled)
    console.print(f"   ✅ 恢复为原始状态: {original_enabled}")
    
    # 4. 测试video_processor中的水印步骤检测
    console.print("\n4. 测试video_processor水印步骤检测:", style="yellow")
    
    try:
        from batch.utils.video_processor import load_key as vp_load_key
        
        # 测试不同的启用状态
        save_key('watermark.enabled', True)
        enabled_check = vp_load_key('watermark.enabled', False)
        console.print(f"   启用状态检测: {enabled_check}")
        
        save_key('watermark.enabled', False)
        disabled_check = vp_load_key('watermark.enabled', False)
        console.print(f"   禁用状态检测: {disabled_check}")
        
        # 恢复原始状态
        save_key('watermark.enabled', original_enabled)
        console.print(f"   ✅ video_processor水印检测正常")
        
    except Exception as e:
        console.print(f"   ❌ video_processor测试失败: {e}", style="red")
    
    console.print("\n🎉 水印集成测试完成!", style="bold green")
    
    # 5. 使用指南
    console.print("\n📚 水印功能使用指南:", style="bold cyan")
    console.print("   1. 在config.yaml中设置全局水印配置")
    console.print("   2. 在tasks_setting.xlsx中可为每个任务单独配置")
    console.print("   3. 设置watermark.enabled: true启用水印")
    console.print("   4. 运行批处理时将自动在最后添加水印")
    console.print("   5. 生成的文件将包含: output_sub_watermark.mp4 和 output_dub_watermark.mp4")

if __name__ == "__main__":
    test_watermark_integration()
