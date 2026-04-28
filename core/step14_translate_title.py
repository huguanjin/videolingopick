"""
标题翻译模块 - 将YouTube英文视频标题翻译为适合B站的中文标题
使用Gemini原生格式API（默认）或OpenAI兼容格式API
支持独立的API配置（地址、密钥、模型）
"""
import os
import sys
import json
import re
import requests
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich import print as rprint
from rich.panel import Panel
from rich.console import Console
from core.config_utils import load_key

console = Console()

# 输出目录
OUTPUT_DIR = 'output'
TITLE_OUTPUT_FILE = 'translated_titles.txt'
TITLE_OUTPUT_JSON = 'translated_titles.json'

SYSTEM_PROMPT = """你是一名专注于科技领域的B站视频本地化专家。你的任务是将YouTube英文视频标题精准地翻译为符合B站社区文化的中文标题。

【翻译规则】
1. **核心原则**：准确传达原意，摒弃生硬直译，采用地道的、面向中文互联网用户的口语化表达。
2. **风格把控**：译文需具备吸引力、感染力和一定的"网感"，可以合理使用"！"、"【】"等符号，但避免过度浮夸或标题党。
3. **信息处理**：
   - 保留核心产品专有名词（如"Veo"、"Sora"、"GPT-4"、"Claude"等），不做翻译。
   - 将"Massive"、"Major"、"Insane"等修饰词转化为"重磅"、"炸裂"、"巨幅"、"逆天"等具有冲击力的中文词汇。
   - 关键数据和对比关系需保留并突出。
4. **格式输出**：必须提供{num_versions}个不同侧重点的翻译版本。"""

USER_PROMPT_TEMPLATE = """【输入标题】
{original_title}

【输出格式】
请严格按照以下格式输出，每个版本单独一行：
- **版本一（直接有力型）：** [翻译结果1]
- **版本二（生动网感型）：** [翻译结果2]
- **版本三（简洁高能型）：** [翻译结果3]"""


def get_title_translate_config():
    """获取标题翻译的API配置，使用独立的配置项"""
    config = {
        'enabled': load_key('title_translate.enabled', True),
        'api_format': load_key('title_translate.api_format', 'gemini'),
        'base_url': load_key('title_translate.base_url', ''),
        'key': load_key('title_translate.key', ''),
        'model': load_key('title_translate.model', 'gemini-2.5-pro'),
        'temperature': load_key('title_translate.temperature', 0.9),
        'versions': load_key('title_translate.versions', 3),
    }
    
    # 如果标题翻译没有配置独立的API，回退到全局API配置
    if not config['base_url'] or config['base_url'] == 'YOUR_API_BASE_URL':
        config['base_url'] = load_key('api.base_url', '')
    if not config['key'] or config['key'] == 'YOUR_GEMINI_API_KEY':
        config['key'] = load_key('api.key', '')
    if not config['model']:
        config['model'] = load_key('api.model', 'gemini-2.5-pro')
    
    return config


def read_original_title(output_dir=OUTPUT_DIR):
    """
    从 original_filenames.txt 中读取真正的原始标题。
    文件格式示例：
        真正的原始标题: Some English Title Here
    返回找到的最后一个原始标题（最新下载的）。
    """
    mapping_file = os.path.join(output_dir, 'original_filenames.txt')
    
    if not os.path.exists(mapping_file):
        rprint(f"[yellow]⚠️ 未找到原始标题文件: {mapping_file}[/yellow]")
        return None
    
    original_title = None
    with open(mapping_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('真正的原始标题:'):
                original_title = line.replace('真正的原始标题:', '').strip()
    
    if original_title:
        rprint(f"[cyan]📝 读取到原始标题: {original_title}[/cyan]")
    else:
        rprint(f"[yellow]⚠️ 在 {mapping_file} 中未找到原始标题[/yellow]")
    
    return original_title


def call_gemini_native_for_title(config, system_prompt, user_prompt, timeout=120):
    """
    使用Gemini原生格式API翻译标题。
    支持 systemInstruction 和 thinkingConfig。
    """
    base_url = config['base_url'].rstrip('/')
    model = config['model']
    api_key = config['key']
    temperature = config.get('temperature', 0.9)
    
    # 构建 Gemini 原生格式的请求 URL，key作为query参数
    url = f"{base_url}/v1beta/models/{model}:generateContent?key={api_key}"
    
    # 构建请求体（包含 systemInstruction）
    payload = {
        "systemInstruction": {
            "parts": [
                {"text": system_prompt}
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": user_prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": temperature,
            "topP": 0.95,
        }
    }
    
    headers = {
        'Content-Type': 'application/json'
    }
    
    rprint(f"[dim]🔗 调用 Gemini API: {base_url}/v1beta/models/{model}:generateContent[/dim]")
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    
    if response.status_code != 200:
        raise Exception(f"Gemini API 错误: {response.status_code} - {response.text}")
    
    result = response.json()
    
    # 解析响应
    candidates = result.get("candidates", [])
    if not candidates:
        raise Exception("Gemini API 未返回候选结果")
    
    content = candidates[0].get("content", {})
    parts = content.get("parts", [])
    
    # 合并所有 text 部分，取最后一个（跳过思考过程）
    text_parts = []
    for part in parts:
        if "text" in part:
            text_parts.append(part["text"])
    
    if not text_parts:
        raise Exception("Gemini API 响应中没有文本内容")
    
    return text_parts[-1]


def call_anthropic_for_title(config, system_prompt, user_prompt, timeout=120):
    """
    使用Anthropic原生格式API翻译标题（/v1/messages 端点）。
    """
    base_url = config['base_url'].rstrip('/')
    model = config['model']
    temperature = config.get('temperature', 0.9)
    
    url = f"{base_url}/v1/messages"
    
    payload = {
        "model": model,
        "system": system_prompt,
        "messages": [
            {"role": "user", "content": user_prompt}
        ],
        "max_tokens": 8192,
        "temperature": temperature,
        "stream": False,
    }
    
    headers = {
        'Content-Type': 'application/json',
        'x-api-key': config['key'],
    }
    
    rprint(f"[dim]\U0001f517 调用 Anthropic API: {base_url}/v1/messages[/dim]")
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    
    if response.status_code != 200:
        raise Exception(f"Anthropic API 错误: {response.status_code} - {response.text}")
    
    result = response.json()
    
    try:
        if "choices" in result:
            return result["choices"][0]["message"]["content"]
        elif "content" in result and isinstance(result["content"], list):
            text_parts = [block["text"] for block in result["content"] if block.get("type") == "text" and block.get("text")]
            if not text_parts:
                raise Exception("Anthropic API 响应中没有文本内容")
            return text_parts[-1]
        else:
            raise Exception(f"未知的响应格式: {result}")
    except (KeyError, IndexError) as e:
        raise Exception(f"解析 Anthropic 响应失败: {e}, response: {result}")


def call_openai_for_title(config, system_prompt, user_prompt, timeout=120):
    """
    使用OpenAI兼容格式API翻译标题。
    """
    from openai import OpenAI
    
    base_url = config['base_url'].strip('/')
    if 'v1' not in base_url:
        base_url += '/v1'
    
    client = OpenAI(api_key=config['key'], base_url=base_url)
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    
    rprint(f"[dim]🔗 调用 OpenAI API: {base_url}[/dim]")
    
    response = client.chat.completions.create(
        model=config['model'],
        messages=messages,
        temperature=config.get('temperature', 0.9),
        timeout=timeout,
    )
    
    return response.choices[0].message.content


def parse_translated_titles(response_text):
    """
    解析LLM返回的翻译结果，提取各版本标题。
    返回结构: [{"version": "版本一（直接有力型）", "title": "翻译结果"}, ...]
    """
    titles = []
    
    # 匹配 **版本X（...）：** ... 格式
    pattern = r'\*\*(.+?)\*\*[：:]\s*(.+)'
    matches = re.findall(pattern, response_text)
    
    if matches:
        for version_label, title_text in matches:
            title_text = title_text.strip().strip('*').strip()
            titles.append({
                "version": version_label.strip(),
                "title": title_text,
            })
    else:
        # 尝试匹配 - 版本X：... 格式
        pattern2 = r'-\s*(.+?)[：:]\s*(.+)'
        matches2 = re.findall(pattern2, response_text)
        if matches2:
            for version_label, title_text in matches2:
                title_text = title_text.strip().strip('*').strip()
                titles.append({
                    "version": version_label.strip(),
                    "title": title_text,
                })
        else:
            # 回退：每行一个结果
            lines = [l.strip() for l in response_text.strip().split('\n') if l.strip()]
            for i, line in enumerate(lines):
                titles.append({
                    "version": f"版本{i+1}",
                    "title": line.lstrip('- ').strip(),
                })
    
    return titles


def save_title_results(original_title, translated_titles, raw_response, output_dir=OUTPUT_DIR):
    """保存翻译结果到文件"""
    os.makedirs(output_dir, exist_ok=True)
    
    # 保存为可读文本
    txt_path = os.path.join(output_dir, TITLE_OUTPUT_FILE)
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write("=" * 60 + "\n")
        f.write("YouTube → B站 标题翻译结果\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"【原始英文标题】\n{original_title}\n\n")
        f.write("【翻译结果】\n")
        for item in translated_titles:
            f.write(f"- {item['version']}：{item['title']}\n")
        f.write("\n" + "=" * 60 + "\n")
        f.write("【LLM 完整输出】\n")
        f.write(raw_response + "\n")
    
    # 保存为JSON（方便程序读取）
    json_path = os.path.join(output_dir, TITLE_OUTPUT_JSON)
    result_data = {
        "original_title": original_title,
        "translated_titles": translated_titles,
        "raw_response": raw_response,
    }
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(result_data, f, ensure_ascii=False, indent=2)
    
    rprint(f"[green]✅ 翻译结果已保存到: {txt_path}[/green]")
    rprint(f"[green]✅ JSON结果已保存到: {json_path}[/green]")
    
    return txt_path, json_path


def translate_title_main(output_dir=OUTPUT_DIR):
    """
    标题翻译主函数。
    从 original_filenames.txt 读取原始标题并翻译为中文。
    """
    config = get_title_translate_config()
    
    if not config['enabled']:
        rprint("[yellow]⚠️ 标题翻译功能已禁用，跳过[/yellow]")
        return None
    
    if not config['key'] or not config['base_url']:
        rprint("[red]❌ 标题翻译API未配置（缺少 key 或 base_url），跳过[/red]")
        return None
    
    # 读取原始标题
    original_title = read_original_title(output_dir)
    if not original_title:
        rprint("[yellow]⚠️ 未找到原始标题，跳过标题翻译[/yellow]")
        return None
    
    num_versions = config.get('versions', 3)
    
    # 构建提示词
    system_prompt = SYSTEM_PROMPT.format(num_versions=num_versions)
    user_prompt = USER_PROMPT_TEMPLATE.format(original_title=original_title)
    
    console.print(Panel(
        f"[bold cyan]正在翻译视频标题...[/bold cyan]\n"
        f"原始标题: {original_title}\n"
        f"API格式: {config['api_format']} | 模型: {config['model']}",
        title="[bold blue]📝 标题翻译",
        border_style="blue"
    ))
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            if config['api_format'] == 'gemini':
                raw_response = call_gemini_native_for_title(config, system_prompt, user_prompt)
            elif config['api_format'] == 'anthropic':
                raw_response = call_anthropic_for_title(config, system_prompt, user_prompt)
            else:
                raw_response = call_openai_for_title(config, system_prompt, user_prompt)
            
            # 解析结果
            translated_titles = parse_translated_titles(raw_response)
            
            if not translated_titles:
                raise ValueError("未能从LLM响应中解析出翻译标题")
            
            # 显示结果
            console.print(Panel(
                "\n".join([f"[bold]{t['version']}[/bold]：{t['title']}" for t in translated_titles]),
                title=f"[bold green]✅ 标题翻译完成（{original_title}）",
                border_style="green"
            ))
            
            # 保存结果
            save_title_results(original_title, translated_titles, raw_response, output_dir)
            
            return {
                "original_title": original_title,
                "translated_titles": translated_titles,
            }
        
        except Exception as e:
            rprint(f"[red]❌ 标题翻译失败 (尝试 {attempt + 1}/{max_retries}): {e}[/red]")
            if attempt < max_retries - 1:
                time.sleep(2)
            else:
                rprint("[red]❌ 标题翻译在多次重试后仍然失败[/red]")
                raise


if __name__ == '__main__':
    # 可通过命令行直接测试
    import argparse
    parser = argparse.ArgumentParser(description='翻译YouTube视频标题为B站中文标题')
    parser.add_argument('--title', type=str, help='直接指定要翻译的英文标题')
    parser.add_argument('--output', type=str, default='output', help='输出目录')
    args = parser.parse_args()
    
    if args.title:
        # 直接翻译指定标题
        config = get_title_translate_config()
        num_versions = config.get('versions', 3)
        system_prompt = SYSTEM_PROMPT.format(num_versions=num_versions)
        user_prompt = USER_PROMPT_TEMPLATE.format(original_title=args.title)
        
        if config['api_format'] == 'gemini':
            raw = call_gemini_native_for_title(config, system_prompt, user_prompt)
        elif config['api_format'] == 'anthropic':
            raw = call_anthropic_for_title(config, system_prompt, user_prompt)
        else:
            raw = call_openai_for_title(config, system_prompt, user_prompt)
        
        titles = parse_translated_titles(raw)
        save_title_results(args.title, titles, raw, args.output)
        
        print("\n翻译结果：")
        for t in titles:
            print(f"  {t['version']}：{t['title']}")
    else:
        # 从 original_filenames.txt 读取
        translate_title_main(args.output)
