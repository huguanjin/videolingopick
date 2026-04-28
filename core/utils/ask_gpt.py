import os
import json
from threading import Lock
import json_repair
import requests
from openai import OpenAI
from core.utils.config_utils import load_key
from rich import print as rprint
from core.utils.decorator import except_handler

# ------------
# cache gpt response
# ------------

LOCK = Lock()
GPT_LOG_FOLDER = 'output/gpt_log'

def _save_cache(model, prompt, resp_content, resp_type, resp, message=None, log_title="default"):
    with LOCK:
        logs = []
        file = os.path.join(GPT_LOG_FOLDER, f"{log_title}.json")
        os.makedirs(os.path.dirname(file), exist_ok=True)
        if os.path.exists(file):
            with open(file, 'r', encoding='utf-8') as f:
                logs = json.load(f)
        logs.append({"model": model, "prompt": prompt, "resp_content": resp_content, "resp_type": resp_type, "resp": resp, "message": message})
        with open(file, 'w', encoding='utf-8') as f:
            json.dump(logs, f, ensure_ascii=False, indent=4)

def _load_cache(prompt, resp_type, log_title):
    with LOCK:
        file = os.path.join(GPT_LOG_FOLDER, f"{log_title}.json")
        if os.path.exists(file):
            with open(file, 'r', encoding='utf-8') as f:
                for item in json.load(f):
                    if item["prompt"] == prompt and item["resp_type"] == resp_type:
                        return item["resp"]
        return False

# ------------
# ask gpt once
# ------------

def _call_gemini_native_api(prompt, resp_type=None, timeout=300):
    """使用 Gemini 原生格式调用 API"""
    base_url = load_key("api.base_url").rstrip('/')
    model = load_key("api.model")
    api_key = load_key("api.key")
    
    # 构建 Gemini 原生格式的请求 URL
    url = f"{base_url}/v1beta/models/{model}:generateContent"
    
    # 构建请求体
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "topP": 0.95,
        }
    }
    
    # 如果需要 JSON 响应，添加相应的配置
    if resp_type == "json":
        payload["generationConfig"]["responseMimeType"] = "application/json"
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    
    if response.status_code != 200:
        raise Exception(f"Gemini API error: {response.status_code} - {response.text}")
    
    result = response.json()
    
    # 解析 Gemini 原生格式的响应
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


def _call_anthropic_native_api(prompt, resp_type=None, timeout=300):
    """使用 Anthropic 原生格式调用 API（/v1/messages 端点）"""
    base_url = load_key("api.base_url").rstrip('/')
    model = load_key("api.model")
    api_key = load_key("api.key")
    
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
    
    if resp_type == "json":
        payload["response_format"] = {"type": "json_object"}
    
    headers = {
        'Content-Type': 'application/json',
        'x-api-key': api_key,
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


def _call_openai_compatible_api(prompt, resp_type=None, timeout=300):
    """使用 OpenAI 兼容格式调用 API"""
    model = load_key("api.model")
    base_url = load_key("api.base_url")
    if 'ark' in base_url:
        base_url = "https://ark.cn-beijing.volces.com/api/v3"  # huoshan base url
    elif 'v1' not in base_url:
        base_url = base_url.strip('/') + '/v1'
    
    client = OpenAI(api_key=load_key("api.key"), base_url=base_url)
    response_format = {"type": "json_object"} if resp_type == "json" and load_key("api.llm_support_json") else None
    
    messages = [{"role": "user", "content": prompt}]
    
    params = dict(
        model=model,
        messages=messages,
        response_format=response_format,
        timeout=timeout
    )
    resp_raw = client.chat.completions.create(**params)
    
    return resp_raw.choices[0].message.content


@except_handler("GPT request failed", retry=5)
def ask_gpt(prompt, resp_type=None, valid_def=None, log_title="default"):
    if not load_key("api.key"):
        raise ValueError("API key is not set")
    # check cache
    cached = _load_cache(prompt, resp_type, log_title)
    if cached:
        rprint("use cache response")
        return cached

    model = load_key("api.model")
    api_format = load_key("api.api_format", "openai")  # 默认使用 openai 格式
    
    # 根据 api_format 选择不同的调用方式
    if api_format == "gemini":
        resp_content = _call_gemini_native_api(prompt, resp_type)
    elif api_format == "anthropic":
        resp_content = _call_anthropic_native_api(prompt, resp_type)
    else:
        resp_content = _call_openai_compatible_api(prompt, resp_type)

    # process and return full result
    if resp_type == "json":
        resp = json_repair.loads(resp_content)
    else:
        resp = resp_content
    
    # check if the response format is valid
    if valid_def:
        valid_resp = valid_def(resp)
        if valid_resp['status'] != 'success':
            _save_cache(model, prompt, resp_content, resp_type, resp, log_title="error", message=valid_resp['message'])
            raise ValueError(f"❎ API response error: {valid_resp['message']}")

    _save_cache(model, prompt, resp_content, resp_type, resp, log_title=log_title)
    return resp


if __name__ == '__main__':
    from rich import print as rprint
    
    result = ask_gpt("""test respond ```json\n{\"code\": 200, \"message\": \"success\"}\n```""", resp_type="json")
    rprint(f"Test json output result: {result}")
