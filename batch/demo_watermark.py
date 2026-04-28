#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
水印功能演示脚本
"""

import sys
import os
import pandas as pd

# 切换到项目根目录
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(project_root)
sys.path.append(project_root)

from core.config_utils import load_key, save_key

def demo_watermark_settings():
    """演示水印设置功能"""
    print("🎨 VideoLingo 批处理水印功能演示")
    print("=" * 50)
    
    # 1. 显示当前全局配置
    print("\n📋 当前全局水印配置:")
    enabled = load_key('watermark.enabled', False)
    text = load_key('watermark.text', '')
    position = load_key('watermark.position', 'topleft')
    fontsize = load_key('watermark.fontsize', 24)
    color = load_key('watermark.font_color', 'FFFFFF')
    opacity = load_key('watermark.opacity', 0.7)
    
    print(f"   启用: {enabled}")
    print(f"   文字: {text[:50]}{'...' if len(text) > 50 else ''}")
    print(f"   位置: {position}")
    print(f"   字体大小: {fontsize}")
    print(f"   颜色: {color}")
    print(f"   透明度: {opacity}")
    
    # 2. 显示Excel配置示例
    print("\n📊 Excel配置示例:")
    try:
        df = pd.read_excel('batch/tasks_setting.xlsx')
        watermark_columns = [col for col in df.columns if 'Watermark' in col]
        print(f"   可用的水印配置列: {watermark_columns}")
        
        if len(df) > 0:
            print(f"   任务数量: {len(df)}")
            # 显示第一行的水印配置（如果有）
            row = df.iloc[0]
            print("   第一个任务的水印配置:")
            for col in watermark_columns:
                value = row.get(col, 'N/A')
                if pd.isna(value):
                    value = '(空 - 使用默认值)'
                print(f"     {col}: {value}")
    except Exception as e:
        print(f"   ⚠️ 读取Excel文件失败: {e}")
    
    # 3. 演示配置更新
    print("\n🔧 演示：临时启用水印")
    original_enabled = load_key('watermark.enabled', False)
    save_key('watermark.enabled', True)
    new_enabled = load_key('watermark.enabled', False)
    print(f"   原始值: {original_enabled} → 新值: {new_enabled}")
    
    # 恢复原始设置
    save_key('watermark.enabled', original_enabled)
    print(f"   已恢复为原始值: {load_key('watermark.enabled', False)}")
    
    print("\n✅ 演示完成！")
    print("\n💡 使用提示:")
    print("   1. 修改 config.yaml 设置全局默认水印")
    print("   2. 在 tasks_setting.xlsx 中为每个任务自定义水印")
    print("   3. 运行批处理时将自动应用水印设置")
    print("   4. 详细说明请查看: batch/WATERMARK_README.md")

if __name__ == "__main__":
    demo_watermark_settings()
