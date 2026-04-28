# 水印功能说明

## 水印 vs 字幕的区别

### 字幕（Subtitles）
- **功能**：显示视频对话、旁白等内容的文字翻译
- **位置**：通常在视频底部（原文）或顶部（译文）
- **时长**：跟随音频时间轴，动态显示
- **文件**：使用SRT文件（src.srt, trans.srt）
- **实现**：通过FFmpeg的subtitles滤镜

### 水印（Watermark）
- **功能**：在视频上叠加固定的文字或图片标识
- **位置**：可自定义（现在默认置顶居中）
- **时长**：固定时长显示（现在默认前15秒）
- **文件**：直接通过配置文件设置文本
- **实现**：通过FFmpeg的drawtext滤镜

## 新的水印功能特性

### 1. 样式与字幕一致
- **字体大小**：17（与译文字幕TRANS_FONT_SIZE一致）
- **字体颜色**：白色（white）
- **描边颜色**：黑色（black）
- **描边宽度**：1像素
- **不透明度**：1.0（完全不透明）

### 2. 位置：置顶居中
- 位置参数：`topcenter`
- 水平居中：`x=(w-text_w)/2`
- 垂直置顶：`y=10+i*(fontsize*1.5)`（多行文本自动换行）

### 3. 显示时长：前15秒
- 使用FFmpeg的enable参数控制时间
- `enable='between(t,0,15)'`：仅在视频0-15秒显示
- 可通过配置文件调整时长

### 4. 应用范围
- ✅ 中文配音视频（output/中文配音.mp4）
- ✅ 英文原声视频（output/英文原声.mp4）
- 两个视频文件都会添加相同的水印

## 配置说明

在 `config.yaml` 中配置水印：

```yaml
watermark:
  enabled: true                    # 是否启用水印
  text: '你的水印文字'              # 支持多行（使用\n换行）
  position: 'topcenter'            # 位置：置顶居中
  fontsize: 17                     # 字体大小（与字幕一致）
  font_color: 'white'              # 字体颜色
  opacity: 1.0                     # 不透明度
  duration: 15                     # 显示时长（秒）
```

### 可选位置参数
- `topcenter`: 置顶居中（推荐，与要求一致）
- `topleft`: 左上角
- `topright`: 右上角
- `center`: 正中间
- `bottomleft`: 左下角
- `bottomright`: 右下角

## 使用方法

### 方法1：通过Streamlit界面
1. 完成字幕或配音处理
2. 在界面上找到"水印处理"区块
3. 点击"添加水印"按钮
4. 系统会自动读取配置并处理

### 方法2：通过批量处理
1. 在 `batch/tasks_setting.xlsx` 中启用水印
2. 运行批量处理脚本
3. 水印会自动添加到所有处理的视频

### 方法3：命令行测试
```bash
python test_watermark.py
```

## 技术实现细节

### FFmpeg命令示例
```bash
ffmpeg -i input.mp4 \
  -vf "drawtext=text='水印文字':x=(w-text_w)/2:y=10:enable='between(t,0,15)':fontsize=17:fontcolor=white@1.0:borderw=1:bordercolor=black:box=0" \
  -codec:a copy \
  output.mp4
```

### 关键参数说明
- `x=(w-text_w)/2`: 水平居中
- `y=10`: 距离顶部10像素
- `enable='between(t,0,15)'`: 仅0-15秒显示
- `fontsize=17`: 字体大小17（与字幕一致）
- `fontcolor=white@1.0`: 白色，不透明度1.0
- `borderw=1`: 描边宽度1像素
- `bordercolor=black`: 黑色描边
- `box=0`: 不使用背景框

## 与字幕样式对比

### 原文字幕（SRC）
```python
FontSize=15
FontName=Arial
PrimaryColour=&HFFFFFF (白色)
OutlineColour=&H000000 (黑色)
OutlineWidth=1
```

### 译文字幕（TRANS）
```python
FontSize=17
FontName=Arial
PrimaryColour=&H00FFFF (黄色)
OutlineColour=&H000000 (黑色)
OutlineWidth=1
BackColour=&H33000000 (半透明黑色背景)
Alignment=2 (底部居中)
MarginV=27
BorderStyle=4
```

### 水印样式
```python
fontsize=17 (与译文字幕一致)
fontcolor=white (白色)
bordercolor=black (黑色描边)
borderw=1 (描边宽度1)
opacity=1.0 (完全不透明)
position=topcenter (置顶居中)
duration=15 (显示15秒)
```

## 注意事项

1. **性能影响**：水印处理需要重新编码视频，可能需要一些时间
2. **GPU加速**：如果检测到NVIDIA GPU，会自动使用h264_nvenc加速
3. **文字转义**：特殊字符会自动处理，支持中文、英文、标点符号等
4. **多行文本**：支持使用`\n`换行符创建多行水印
5. **时长限制**：duration参数控制显示时长，建议15-30秒

## 示例效果

假设水印文本为：
```
国内外大模型中转，无需梯子
企业站：xiaohumini.site
```

效果：
- 在视频顶部居中显示
- 白色文字，黑色描边（类似字幕）
- 仅在视频前15秒显示
- 自动换行，保持居中对齐
- 同时出现在中文配音和英文原声视频中
