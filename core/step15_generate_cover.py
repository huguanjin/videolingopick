"""
封面生成模块 - 基于原始封面图和翻译后的中文标题，生成B站风格的新封面图片
使用Gemini原生格式API的图片生成能力（gemini-3-pro-image-preview）
流程：
  1. 以原始封面 + 中文标题 → 生成16:9翻译封面
  2. 以16:9封面为参考 → 生成4:3封面
  3. 以16:9封面为参考 → 生成3:4封面
"""
import os
import sys
import json
import base64
import requests
import time
import glob

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich import print as rprint
from rich.panel import Panel
from rich.console import Console
from core.config_utils import load_key

console = Console()

# 输出目录与文件名
OUTPUT_DIR = 'output'
COVER_16_9 = 'cover_16_9.png'
COVER_4_3 = 'cover_4_3.png'
COVER_3_4 = 'cover_3_4.png'
COVER_RESULTS_JSON = 'cover_results.json'

# ======================== 提示词模板 ======================== #

PROMPT_16_9 = """Bilibili style video thumbnail, 16:9 aspect ratio. Maintain the original image's composition, subject, colors, and lighting with extreme fidelity. Replace all existing text with the following Chinese title: "{chinese_title}". The new title must be rendered in a bold, vibrant, high-saturation sans-serif font. Incorporate neon pink and blue gradient or bright orange and yellow hues for the text color. Ensure the title has a prominent white stroke and a deep, clear drop shadow. The text layout should be dynamic, energetic, and young, avoiding obstruction of faces or key visual elements. Add subtle glowing effects to key words if possible. Overall aesthetic should be high impact and trending on Bilibili tech/information channels."""

PROMPT_RESIZE = """Adapt this Bilibili-style video thumbnail to {aspect_ratio} aspect ratio. Maintain the image content, Chinese title text, composition style, colors, lighting, and text effects (bold font, gradient colors, white stroke, drop shadow, glowing effects) with extreme fidelity. Ensure the Chinese title remains fully visible and prominently displayed. Adjust the layout naturally to fit the new aspect ratio without cropping important visual elements or text. The overall high-impact Bilibili trending aesthetic must be preserved."""


# ======================== 配置读取 ======================== #

def get_cover_gen_config():
    """获取封面生成的API配置"""
    config = {
        'enabled': load_key('cover_gen.enabled', True),
        'api_format': load_key('cover_gen.api_format', 'gemini'),
        'base_url': load_key('cover_gen.base_url', ''),
        'key': load_key('cover_gen.key', ''),
        'model': load_key('cover_gen.model', 'gemini-3-pro-image-preview'),
        'title_version': load_key('cover_gen.title_version', 1),
    }

    # 回退到全局API配置
    if not config['base_url'] or config['base_url'] == 'YOUR_API_BASE_URL':
        config['base_url'] = load_key('api.base_url', '')
    if not config['key'] or config['key'] == 'YOUR_API_KEY':
        config['key'] = load_key('api.key', '')

    return config


# ======================== 辅助函数 ======================== #

def find_thumbnail(output_dir=OUTPUT_DIR):
    """在 output 目录中查找下载的封面图片（.jpg/.png/.webp）"""
    for ext in ('*.jpg', '*.jpeg', '*.png', '*.webp'):
        matches = glob.glob(os.path.join(output_dir, ext))
        # 排除我们自己生成的封面文件
        matches = [
            m for m in matches
            if os.path.basename(m) not in (COVER_16_9, COVER_4_3, COVER_3_4)
        ]
        if matches:
            # 返回最大的那个（通常是封面）
            matches.sort(key=lambda f: os.path.getsize(f), reverse=True)
            return matches[0]
    return None


def get_chinese_title(output_dir=OUTPUT_DIR, version_index=0):
    """
    从 translated_titles.json 中读取翻译后的中文标题。
    version_index: 0-based，默认取第一个版本。
    """
    json_path = os.path.join(output_dir, 'translated_titles.json')
    if not os.path.exists(json_path):
        return None

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    titles = data.get('translated_titles', [])
    if not titles:
        return None

    idx = max(0, min(version_index, len(titles) - 1))
    return titles[idx].get('title', None)


def image_to_base64(image_path):
    """将图片文件转换为 base64 编码字符串"""
    with open(image_path, 'rb') as f:
        return base64.b64encode(f.read()).decode('utf-8')


def get_mime_type(image_path):
    """根据文件扩展名返回 MIME 类型"""
    ext = os.path.splitext(image_path)[1].lower()
    mime_map = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.webp': 'image/webp',
    }
    return mime_map.get(ext, 'image/jpeg')


# ======================== API 调用 ======================== #

def call_gemini_image_api(config, prompt, reference_image_path, aspect_ratio, timeout=180):
    """
    调用 Gemini 原生格式图片生成 API。
    参数：
        config: API配置字典
        prompt: 文本提示词
        reference_image_path: 参考图片路径
        aspect_ratio: 目标宽高比，例如 "16:9", "4:3", "3:4"
        timeout: 请求超时时间（秒）
    返回：
        生成的图片 bytes 数据
    """
    base_url = config['base_url'].rstrip('/')
    model = config['model']
    api_key = config['key']

    url = f"{base_url}/v1beta/models/{model}:generateContent?key={api_key}"

    # 读取参考图片
    image_b64 = image_to_base64(reference_image_path)
    mime_type = get_mime_type(reference_image_path)

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {
                        "inlineData": {
                            "mimeType": mime_type,
                            "data": image_b64
                        }
                    }
                ]
            }
        ],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": {
                "aspectRatio": aspect_ratio,
                "imageSize": "1K"
            }
        }
    }

    headers = {
        'Content-Type': 'application/json'
    }

    rprint(f"[dim]🔗 调用 Gemini Image API: {base_url}/v1beta/models/{model}:generateContent  宽高比={aspect_ratio}[/dim]")

    response = requests.post(url, json=payload, headers=headers, timeout=timeout)

    if response.status_code != 200:
        raise Exception(f"Gemini Image API 错误: {response.status_code} - {response.text[:500]}")

    result = response.json()

    # 解析响应，提取图片数据
    candidates = result.get("candidates", [])
    if not candidates:
        raise Exception("Gemini Image API 未返回候选结果")

    content = candidates[0].get("content", {})
    parts = content.get("parts", [])

    # 寻找图片数据部分（API 响应使用 camelCase: inlineData）
    image_data = None
    text_response = None
    for part in parts:
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and "data" in inline:
            image_data = base64.b64decode(inline["data"])
            break
        if "text" in part:
            text_response = part["text"]

    if image_data is None:
        error_msg = f"Gemini Image API 响应中没有图片数据"
        if text_response:
            error_msg += f"，文本响应: {text_response[:200]}"
        raise Exception(error_msg)

    return image_data


# ======================== GPT Image API 调用 ======================== #

# 宽高比 → GPT images API size 参数映射（传比例字符串，符合该服务商要求）
ASPECT_RATIO_TO_GPT_SIZE = {
    "16:9": "16:9",
    "4:3":  "4:3",
    "3:4":  "3:4",
}


def call_gpt_image_edit_api(config, prompt, reference_image_path, size, timeout=300):
    """
    调用 GPT 图片编辑 API（POST /v1/images/edits），以参考图为基础生成新图。
    参数：
        config: API配置字典
        prompt: 文本提示词
        reference_image_path: 参考图片路径
        size: 目标尺寸字符串，例如 "1536x1024"
        timeout: 请求超时时间（秒）
    返回：
        生成的图片 bytes 数据
    """
    base_url = config['base_url'].rstrip('/')
    model = config['model']
    api_key = config['key']

    url = f"{base_url}/v1/images/edits"
    headers = {'Authorization': f"Bearer {api_key}"}

    rprint(f"[dim]🔗 调用 GPT Image Edit API: {url}  比例={size}[/dim]")

    with open(reference_image_path, 'rb') as img_file:
        files = {'image': (os.path.basename(reference_image_path), img_file, get_mime_type(reference_image_path))}
        data = {
            'prompt': prompt,
            'model':  model,
            'n':      '1',
            'size':   size,
        }
        response = requests.post(url, headers=headers, files=files, data=data, timeout=timeout)

    if response.status_code != 200:
        raise Exception(f"GPT Image Edit API 错误: {response.status_code} - {response.text[:500]}")

    result = response.json()
    image_list = result.get('data', [])
    if not image_list:
        raise Exception(f"GPT Image Edit API 未返回图片数据，响应: {str(result)[:300]}")

    item = image_list[0]
    if 'b64_json' in item and item['b64_json']:
        return base64.b64decode(item['b64_json'])
    elif 'url' in item and item['url']:
        dl = requests.get(item['url'], timeout=60)
        dl.raise_for_status()
        return dl.content
    else:
        raise Exception(f"GPT Image Edit API 响应中既无 b64_json 也无 url，响应: {str(item)[:300]}")


def call_gpt_image_generate_api(config, prompt, size, timeout=300):
    """
    调用 GPT 文生图 API（POST /v1/images/generations），无参考图场景使用。
    参数：
        config: API配置字典
        prompt: 文本提示词
        size: 目标尺寸字符串，例如 "1536x1024"
        timeout: 请求超时时间（秒）
    返回：
        生成的图片 bytes 数据
    """
    base_url = config['base_url'].rstrip('/')
    model = config['model']
    api_key = config['key']

    url = f"{base_url}/v1/images/generations"
    headers = {
        'Authorization': f"Bearer {api_key}",
        'Content-Type':  'application/json',
    }
    payload = {
        'prompt': prompt,
        'model':  model,
        'n':      1,
        'size':   size,
    }

    rprint(f"[dim]🔗 调用 GPT Image Generate API: {url}  比例={size}[/dim]")

    response = requests.post(url, headers=headers, json=payload, timeout=timeout)

    if response.status_code != 200:
        raise Exception(f"GPT Image Generate API 错误: {response.status_code} - {response.text[:500]}")

    result = response.json()
    image_list = result.get('data', [])
    if not image_list:
        raise Exception(f"GPT Image Generate API 未返回图片数据，响应: {str(result)[:300]}")

    item = image_list[0]
    if 'b64_json' in item and item['b64_json']:
        return base64.b64decode(item['b64_json'])
    elif 'url' in item and item['url']:
        dl = requests.get(item['url'], timeout=60)
        dl.raise_for_status()
        return dl.content
    else:
        raise Exception(f"GPT Image Generate API 响应中既无 b64_json 也无 url，响应: {str(item)[:300]}")


# ======================== 生成流程 ======================== #

def generate_cover_16_9(config, chinese_title, thumbnail_path, output_dir=OUTPUT_DIR, max_retries=3):
    """
    步骤1：以原始封面为参考，生成16:9的翻译封面。
    使用 Gemini 原生格式图片 API。
    """
    prompt = PROMPT_16_9.format(chinese_title=chinese_title)
    output_path = os.path.join(output_dir, COVER_16_9)

    console.print(Panel(
        f"[bold cyan]正在生成 16:9 封面...[/bold cyan]\n"
        f"中文标题: {chinese_title}\n"
        f"参考图片: {os.path.basename(thumbnail_path)}",
        title="[bold blue]🖼️ 封面生成 - 16:9",
        border_style="blue"
    ))

    for attempt in range(max_retries):
        try:
            image_bytes = call_gemini_image_api(
                config, prompt, thumbnail_path, "16:9"
            )
            with open(output_path, 'wb') as f:
                f.write(image_bytes)
            rprint(f"[green]✅ 16:9 封面已保存: {output_path} ({len(image_bytes)/1024:.1f} KB)[/green]")
            return output_path
        except Exception as e:
            rprint(f"[red]❌ 16:9 封面生成失败 (尝试 {attempt + 1}/{max_retries}): {e}[/red]")
            if attempt < max_retries - 1:
                time.sleep(3)
            else:
                raise


def generate_cover_resized(config, source_image_path, aspect_ratio, output_filename, output_dir=OUTPUT_DIR, max_retries=3):
    """
    步骤2/3：以已生成的16:9封面为参考，调整为其他宽高比。
    使用 Gemini 原生格式图片 API。
    """
    prompt = PROMPT_RESIZE.format(aspect_ratio=aspect_ratio)
    output_path = os.path.join(output_dir, output_filename)

    console.print(Panel(
        f"[bold cyan]正在生成 {aspect_ratio} 封面...[/bold cyan]\n"
        f"参考图片: {os.path.basename(source_image_path)}",
        title=f"[bold blue]🖼️ 封面生成 - {aspect_ratio}",
        border_style="blue"
    ))

    for attempt in range(max_retries):
        try:
            image_bytes = call_gemini_image_api(
                config, prompt, source_image_path, aspect_ratio
            )
            with open(output_path, 'wb') as f:
                f.write(image_bytes)
            rprint(f"[green]✅ {aspect_ratio} 封面已保存: {output_path} ({len(image_bytes)/1024:.1f} KB)[/green]")
            return output_path
        except Exception as e:
            rprint(f"[red]❌ {aspect_ratio} 封面生成失败 (尝试 {attempt + 1}/{max_retries}): {e}[/red]")
            if attempt < max_retries - 1:
                time.sleep(3)
            else:
                raise


# ======================== GPT 生成流程（不修改 Gemini 流程）======================== #

def generate_cover_16_9_gpt(config, chinese_title, thumbnail_path, output_dir=OUTPUT_DIR, max_retries=3):
    """
    步骤1（GPT）：以原始封面为参考，生成16:9的翻译封面。
    使用 GPT 图片编辑 API（/v1/images/edits）。
    """
    prompt = PROMPT_16_9.format(chinese_title=chinese_title)
    output_path = os.path.join(output_dir, COVER_16_9)
    size = ASPECT_RATIO_TO_GPT_SIZE["16:9"]

    console.print(Panel(
        f"[bold cyan]正在生成 16:9 封面（GPT）...[/bold cyan]\n"
        f"中文标题: {chinese_title}\n"
        f"参考图片: {os.path.basename(thumbnail_path)}",
        title="[bold blue]🖼️ 封面生成 - 16:9 (GPT)",
        border_style="blue"
    ))

    for attempt in range(max_retries):
        try:
            image_bytes = call_gpt_image_edit_api(config, prompt, thumbnail_path, size)
            with open(output_path, 'wb') as f:
                f.write(image_bytes)
            rprint(f"[green]✅ 16:9 封面（GPT）已保存: {output_path} ({len(image_bytes)/1024:.1f} KB)[/green]")
            return output_path
        except Exception as e:
            rprint(f"[red]❌ 16:9 封面（GPT）生成失败 (尝试 {attempt + 1}/{max_retries}): {e}[/red]")
            if attempt < max_retries - 1:
                time.sleep(3)
            else:
                raise


def generate_cover_resized_gpt(config, source_image_path, aspect_ratio, output_filename, output_dir=OUTPUT_DIR, max_retries=3):
    """
    步骤2/3（GPT）：以已生成的16:9封面为参考，调整为其他宽高比。
    使用 GPT 图片编辑 API（/v1/images/edits）。
    """
    prompt = PROMPT_RESIZE.format(aspect_ratio=aspect_ratio)
    output_path = os.path.join(output_dir, output_filename)
    size = ASPECT_RATIO_TO_GPT_SIZE.get(aspect_ratio, aspect_ratio)

    console.print(Panel(
        f"[bold cyan]正在生成 {aspect_ratio} 封面（GPT）...[/bold cyan]\n"
        f"参考图片: {os.path.basename(source_image_path)}",
        title=f"[bold blue]🖼️ 封面生成 - {aspect_ratio} (GPT)",
        border_style="blue"
    ))

    for attempt in range(max_retries):
        try:
            image_bytes = call_gpt_image_edit_api(config, prompt, source_image_path, size)
            with open(output_path, 'wb') as f:
                f.write(image_bytes)
            rprint(f"[green]✅ {aspect_ratio} 封面（GPT）已保存: {output_path} ({len(image_bytes)/1024:.1f} KB)[/green]")
            return output_path
        except Exception as e:
            rprint(f"[red]❌ {aspect_ratio} 封面（GPT）生成失败 (尝试 {attempt + 1}/{max_retries}): {e}[/red]")
            if attempt < max_retries - 1:
                time.sleep(3)
            else:
                raise


def save_cover_results(chinese_title, cover_paths, output_dir=OUTPUT_DIR):
    """保存封面生成结果到JSON"""
    json_path = os.path.join(output_dir, COVER_RESULTS_JSON)
    result_data = {
        "chinese_title": chinese_title,
        "covers": {
            "16:9": cover_paths.get("16:9", ""),
            "4:3": cover_paths.get("4:3", ""),
            "3:4": cover_paths.get("3:4", ""),
        }
    }
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(result_data, f, ensure_ascii=False, indent=2)
    rprint(f"[green]✅ 封面结果已保存到: {json_path}[/green]")
    return json_path


# ======================== 主函数 ======================== #

def generate_cover_main(output_dir=OUTPUT_DIR):
    """
    封面生成主函数。
    流程：
      1. 读取配置、找到原始封面、获取中文标题
      2. 调用API生成 16:9 翻译封面
      3. 以 16:9 封面为参考，生成 4:3 封面
      4. 以 16:9 封面为参考，生成 3:4 封面
      5. 保存结果
    """
    config = get_cover_gen_config()

    if not config['enabled']:
        rprint("[yellow]⚠️ 封面生成功能已禁用，跳过[/yellow]")
        return None

    if not config['key'] or not config['base_url']:
        rprint("[red]❌ 封面生成API未配置（缺少 key 或 base_url），跳过[/red]")
        return None

    # 查找原始封面图片
    thumbnail_path = find_thumbnail(output_dir)
    if not thumbnail_path:
        rprint("[yellow]⚠️ 未找到原始封面图片，跳过封面生成[/yellow]")
        return None

    rprint(f"[cyan]🖼️ 找到原始封面: {thumbnail_path}[/cyan]")

    # 获取翻译后的中文标题
    version_index = config.get('title_version', 1) - 1  # 转为 0-based
    chinese_title = get_chinese_title(output_dir, version_index)
    if not chinese_title:
        rprint("[yellow]⚠️ 未找到翻译后的中文标题，跳过封面生成。请先执行标题翻译步骤。[/yellow]")
        return None

    rprint(f"[cyan]📝 使用中文标题: {chinese_title}[/cyan]")

    cover_paths = {}

    # 根据 api_format 选择调用哪套生成函数
    api_format = config.get('api_format', 'gemini')
    if api_format == 'openai_image':
        _gen_16_9 = generate_cover_16_9_gpt
        _gen_resized = generate_cover_resized_gpt
        rprint(f"[cyan]🎨 使用 GPT Image API 生成封面[/cyan]")
    else:
        _gen_16_9 = generate_cover_16_9
        _gen_resized = generate_cover_resized
        rprint(f"[cyan]🎨 使用 Gemini Image API 生成封面[/cyan]")

    # 检查已有封面文件
    path_16_9 = os.path.join(output_dir, COVER_16_9)
    path_4_3 = os.path.join(output_dir, COVER_4_3)
    path_3_4 = os.path.join(output_dir, COVER_3_4)

    # === 步骤1: 生成 16:9 翻译封面（已存在则跳过）===
    if os.path.exists(path_16_9) and os.path.getsize(path_16_9) > 0:
        rprint(f"[green]✅ 16:9 封面已存在，跳过生成: {path_16_9}[/green]")
        cover_16_9_path = path_16_9
    else:
        cover_16_9_path = _gen_16_9(config, chinese_title, thumbnail_path, output_dir)
    cover_paths["16:9"] = cover_16_9_path

    # === 步骤2: 以 16:9 封面为参考，生成 4:3 封面（已存在则跳过）===
    if os.path.exists(path_4_3) and os.path.getsize(path_4_3) > 0:
        rprint(f"[green]✅ 4:3 封面已存在，跳过生成: {path_4_3}[/green]")
        cover_paths["4:3"] = path_4_3
    else:
        try:
            cover_4_3_path = _gen_resized(
                config, cover_16_9_path, "4:3", COVER_4_3, output_dir
            )
            cover_paths["4:3"] = cover_4_3_path
        except Exception as e:
            rprint(f"[yellow]⚠️ 4:3 封面生成失败（非致命）: {e}[/yellow]")

    # === 步骤3: 以 16:9 封面为参考，生成 3:4 封面（已存在则跳过）===
    if os.path.exists(path_3_4) and os.path.getsize(path_3_4) > 0:
        rprint(f"[green]✅ 3:4 封面已存在，跳过生成: {path_3_4}[/green]")
        cover_paths["3:4"] = path_3_4
    else:
        try:
            cover_3_4_path = _gen_resized(
                config, cover_16_9_path, "3:4", COVER_3_4, output_dir
            )
            cover_paths["3:4"] = cover_3_4_path
        except Exception as e:
            rprint(f"[yellow]⚠️ 3:4 封面生成失败（非致命）: {e}[/yellow]")

    # 保存结果
    save_cover_results(chinese_title, cover_paths, output_dir)

    # 汇总输出
    console.print(Panel(
        "\n".join([
            f"[bold]16:9[/bold]：{cover_paths.get('16:9', '❌ 失败')}",
            f"[bold]4:3[/bold] ：{cover_paths.get('4:3', '❌ 失败')}",
            f"[bold]3:4[/bold] ：{cover_paths.get('3:4', '❌ 失败')}",
            f"\n中文标题：{chinese_title}",
        ]),
        title="[bold green]✅ 封面生成完成",
        border_style="green"
    ))

    return {
        "chinese_title": chinese_title,
        "cover_paths": cover_paths,
    }


# ======================== CLI 入口 ======================== #

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='生成B站风格翻译封面图片')
    parser.add_argument('--output', type=str, default='output', help='输出目录')
    parser.add_argument('--title', type=str, help='直接指定中文标题（覆盖自动读取）')
    parser.add_argument('--image', type=str, help='直接指定参考图片路径（覆盖自动查找）')
    args = parser.parse_args()

    if args.title or args.image:
        config = get_cover_gen_config()
        title = args.title or get_chinese_title(args.output) or "测试标题"
        image = args.image or find_thumbnail(args.output)
        if not image:
            print("❌ 未找到参考图片，请使用 --image 指定")
            sys.exit(1)
        print(f"中文标题: {title}")
        print(f"参考图片: {image}")

        # 生成 16:9
        path_16_9 = generate_cover_16_9(config, title, image, args.output)
        print(f"16:9 封面: {path_16_9}")

        # 生成 4:3
        try:
            path_4_3 = generate_cover_resized(config, path_16_9, "4:3", COVER_4_3, args.output)
            print(f"4:3 封面: {path_4_3}")
        except Exception as e:
            print(f"4:3 生成失败: {e}")

        # 生成 3:4
        try:
            path_3_4 = generate_cover_resized(config, path_16_9, "3:4", COVER_3_4, args.output)
            print(f"3:4 封面: {path_3_4}")
        except Exception as e:
            print(f"3:4 生成失败: {e}")
    else:
        generate_cover_main(args.output)
