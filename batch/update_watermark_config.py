#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
更新批处理配置文件，添加水印相关列
"""

import pandas as pd
import sys
import os

def update_batch_config():
    """更新批处理配置文件，添加水印相关列"""
    file_path = 'tasks_setting.xlsx'
    
    if not os.path.exists(file_path):
        print(f"错误: 文件 {file_path} 不存在")
        return False
    
    try:
        # 读取现有数据
        df = pd.read_excel(file_path)
        print(f"原始列: {df.columns.tolist()}")
        
        # 检查是否已经有水印列
        watermark_columns = ['Watermark Enabled', 'Watermark Text', 'Watermark Position', 
                           'Watermark FontSize', 'Watermark Color', 'Watermark Opacity']
        
        has_watermark_cols = any(col in df.columns for col in watermark_columns)
        
        if has_watermark_cols:
            print("水印列已存在，无需更新")
            return True
        
        # 添加水印相关列，设置默认值
        df['Watermark Enabled'] = 0  # 0 = 不启用, 1 = 启用
        df['Watermark Text'] = ''     # 可选：自定义水印文字
        df['Watermark Position'] = '' # 可选：自定义位置
        df['Watermark FontSize'] = '' # 可选：自定义字体大小
        df['Watermark Color'] = ''    # 可选：自定义颜色
        df['Watermark Opacity'] = ''  # 可选：自定义透明度
        
        # 保存更新后的文件
        df.to_excel(file_path, index=False)
        print(f"成功更新配置文件，新增列: {watermark_columns}")
        print(f"新的列: {df.columns.tolist()}")
        print("\n说明:")
        print("- Watermark Enabled: 1=启用水印, 0=不启用 (留空则使用config.yaml中的enabled设置)")
        print("- 其他水印列留空时将使用config.yaml中的默认值")
        print("- 非空值将覆盖config.yaml的对应设置")
        
        return True
        
    except Exception as e:
        print(f"更新配置文件时出错: {str(e)}")
        return False

if __name__ == "__main__":
    if update_batch_config():
        print("\n✅ 批处理配置文件更新成功!")
    else:
        print("\n❌ 批处理配置文件更新失败!")
        sys.exit(1)
