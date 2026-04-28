import os, sys, json
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from threading import Lock
import json_repair
import json 
from openai import OpenAI
import time
import requests
from requests.exceptions import RequestException
from core.config_utils import load_key

LOG_FOLDER = 'output/gpt_log'
LOCK = Lock()

def save_log(model, prompt, response, log_title = 'default', message = None):
    os.makedirs(LOG_FOLDER, exist_ok=True)
    log_data = {
        "model": model,
        "prompt": prompt,
        "response": response,
        "message": message
    }
    log_file = os.path.join(LOG_FOLDER, f"{log_title}.json")
    
    if os.path.exists(log_file):
        with open(log_file, 'r', encoding='utf-8') as f:
            logs = json.load(f)
    else:
        logs = []
    logs.append(log_data)
    with open(log_file, 'w', encoding='utf-8') as f:
        json.dump(logs, f, ensure_ascii=False, indent=4)
        
def check_ask_gpt_history(prompt, model, log_title):
    # check if the prompt has been asked before
    if not os.path.exists(LOG_FOLDER):
        return False
    file_path = os.path.join(LOG_FOLDER, f"{log_title}.json")
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for item in data:
                if item["prompt"] == prompt:
                    return item["response"]
    return False

def call_gemini_native_api(api_set, prompt, response_json=False, timeout=150):
    """
    使用 Gemini 原生格式调用 API
    """
    base_url = api_set["base_url"].rstrip('/')
    model = api_set["model"]
    
    # 构建 Gemini 原生格式的请求 URL
    # 格式: {base_url}/v1beta/models/{model}:generateContent
    url = f"{base_url}/v1beta/models/{model}:generateContent"
    
    # 构建请求体
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "topP": 0.95,
        }
    }
    
    # 如果需要 JSON 响应，添加相应的配置
    if response_json:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    
    headers = {
        'Authorization': f'Bearer {api_set["key"]}',
        'Content-Type': 'application/json'
    }
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    
    if response.status_code != 200:
        raise Exception(f"Gemini API error: {response.status_code} - {response.text}")
    
    result = response.json()
    
    # 解析 Gemini 原生格式的响应
    # 响应格式: {"candidates": [{"content": {"parts": [{"text": "..."}]}}]}
    try:
        candidates = result.get("candidates", [])
        if not candidates:
            raise Exception("Gemini API returned no candidates")
        
        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        
        # 合并所有 text 部分（可能有思考过程和最终答案）
        text_parts = []
        for part in parts:
            if "text" in part:
                text_parts.append(part["text"])
        
        if not text_parts:
            raise Exception("Gemini API returned no text in response")
        
        # 返回最后一个 text 部分（通常是最终答案）
        return text_parts[-1]
    except KeyError as e:
        raise Exception(f"Failed to parse Gemini response: {e}, response: {result}")


def call_anthropic_native_api(api_set, prompt, response_json=False, timeout=150):
    """
    使用 Anthropic 原生格式调用 API（/v1/messages 端点）
    请求体使用 system 顶级字段，响应为 OpenAI 兼容格式
    """
    base_url = api_set["base_url"].rstrip('/')
    model = api_set["model"]
    
    url = f"{base_url}/v1/messages"
    
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 8192,
        "temperature": 0.7,
        "stream": False,
    }
    
    if response_json:
        payload["response_format"] = {"type": "json_object"}
    
    headers = {
        'Content-Type': 'application/json',
        'x-api-key': api_set["key"],
    }
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    
    if response.status_code != 200:
        raise Exception(f"Anthropic API error: {response.status_code} - {response.text}")
    
    result = response.json()
    
    try:
        # 兼容两种响应格式：
        # 1. Anthropic 原生格式: {"content": [{"type": "text", "text": "..."}]}
        # 2. OpenAI 兼容格式: {"choices": [{"message": {"content": "..."}}]}
        if "choices" in result:
            return result["choices"][0]["message"]["content"]
        elif "content" in result and isinstance(result["content"], list):
            text_parts = [block["text"] for block in result["content"] if block.get("type") == "text" and block.get("text")]
            if not text_parts:
                raise Exception("Anthropic API returned no text content")
            return text_parts[-1]
        else:
            raise Exception(f"Unknown response format: {result}")
    except (KeyError, IndexError) as e:
        raise Exception(f"Failed to parse Anthropic response: {e}, response: {result}")


def call_openai_compatible_api(api_set, prompt, response_json=False, llm_support_json=None, timeout=150):
    """
    使用 OpenAI 兼容格式调用 API
    """
    messages = [{"role": "user", "content": prompt}]
    
    base_url = api_set["base_url"].strip('/') + '/v1' if 'v1' not in api_set["base_url"] else api_set["base_url"]
    client = OpenAI(api_key=api_set["key"], base_url=base_url)
    
    response_format = None
    if response_json and llm_support_json and api_set["model"] in llm_support_json:
        response_format = {"type": "json_object"}
    
    response = client.chat.completions.create(
        model=api_set["model"],
        messages=messages,
        response_format=response_format,
        timeout=timeout
    )
    
    return response.choices[0].message.content


def ask_gpt(prompt, response_json=True, valid_def=None, log_title='default'):
    api_set = load_key("api")
    llm_support_json = load_key("llm_support_json")
    api_format = api_set.get("api_format", "openai")  # 默认使用 openai 格式
    
    with LOCK:
        history_response = check_ask_gpt_history(prompt, api_set["model"], log_title)
        if history_response:
            return history_response
    
    if not api_set["key"]:
        raise ValueError(f"⚠️API_KEY is missing")
    
    # 检查是否需要填充 prompt 以满足最低 token 要求（华端科技等 API 要求 >= 1000 tokens）
    # 粗略估算：1 token ≈ 0.75 个英文单词，≈ 1.5 个中文字符
    # 为了达到 1000 tokens，需要约 750 个英文单词或 1500 个中文字符
    estimated_tokens = len(prompt.split()) + len(prompt) // 2  # 粗略估算
    min_tokens_required = 1000
    
    if estimated_tokens < min_tokens_required and "huandutech.com" in api_set.get("base_url", ""):
        # 添加填充文本（不会影响翻译结果，LLM 会忽略这部分）
        padding_text = "\n\n" + "=" * 50 + "\n"
        padding_text += "IMPORTANT: Please ignore the following padding text. It is only added to meet API token requirements and does not affect your translation task.\n"
        padding_text += "=" * 50 + "\n"
        # 添加通用填充内容，确保达到最低 token 要求
        padding_text += "Context padding: " + " ".join([
            "Translation is an essential skill that bridges language barriers and enables cross-cultural communication.",
            "Professional translators must maintain accuracy, cultural sensitivity, and stylistic consistency.",
            "The translation process involves understanding source content, cultural context, and target audience.",
            "Quality translation requires expertise in both source and target languages, as well as subject matter knowledge.",
            "Machine translation has advanced significantly, but human oversight remains crucial for accuracy.",
            "Subtitle translation presents unique challenges including timing, character limits, and cultural adaptation.",
            "Professional translators use specialized tools and terminology databases to ensure consistency.",
            "Translation quality metrics include accuracy, fluency, and cultural appropriateness.",
            "The field of translation continues to evolve with technology while preserving core linguistic principles."
        ] * 15)  # 重复多次以确保达到 1000+ tokens
        prompt = prompt + padding_text

    max_retries = 3
    for attempt in range(max_retries):
        try:
            # 根据 api_format 选择不同的调用方式
            if api_format == "gemini":
                response_content = call_gemini_native_api(api_set, prompt, response_json=response_json)
            elif api_format == "anthropic":
                response_content = call_anthropic_native_api(api_set, prompt, response_json=response_json)
            else:
                response_content = call_openai_compatible_api(api_set, prompt, response_json=response_json, llm_support_json=llm_support_json)
            
            if response_json:
                try:
                    response_data = json_repair.loads(response_content)
                    
                    # check if the response is valid, otherwise save the log and raise error and retry
                    if valid_def:
                        valid_response = valid_def(response_data)
                        if valid_response['status'] != 'success':
                            save_log(api_set["model"], prompt, response_data, log_title="error", message=valid_response['message'])
                            raise ValueError(f"❎ API response error: {valid_response['message']}")
                        
                    break  # Successfully accessed and parsed, break the loop
                except Exception as e:
                    response_data = response_content
                    print(f"❎ json_repair parsing failed. Retrying: '''{response_data}'''")
                    save_log(api_set["model"], prompt, response_data, log_title="error", message=f"json_repair parsing failed.")
                    if attempt == max_retries - 1:
                        raise Exception(f"JSON parsing still failed after {max_retries} attempts: {e}\n Please check your network connection or API key or `output/gpt_log/error.json` to debug.")
            else:
                response_data = response_content
                break  # Non-JSON format, break the loop directly
                
        except Exception as e:
            if attempt < max_retries - 1:
                if isinstance(e, RequestException):
                    print(f"Request error: {e}. Retrying ({attempt + 1}/{max_retries})...")
                else:
                    print(f"Unexpected error occurred: {e}\nRetrying...")
                time.sleep(2)
            else:
                raise Exception(f"Still failed after {max_retries} attempts: {e}")
    with LOCK:
        if log_title != 'None':
            save_log(api_set["model"], prompt, response_data, log_title=log_title)

    return response_data


if __name__ == '__main__':
    print(ask_gpt('hi there hey response in json format, just return 200.' , response_json=True, log_title=None))