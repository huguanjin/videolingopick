import requests
from core.utils import load_key

def azure_tts(text: str, save_path: str) -> None:
    url = "https://api.302.ai/cognitiveservices/v1"
    
    API_KEY = load_key("azure_tts.api_key")
    voice = load_key("azure_tts.voice")
    
    # 检查API密钥是否已配置
    if API_KEY == "YOUR_302_API_KEY" or not API_KEY:
        raise ValueError("Azure TTS API key is not configured. Please set your 302.ai API key in config.yaml")
    
    payload = f"""<speak version='1.0' xml:lang='zh-CN'><voice name='{voice}'>{text}</voice></speak>"""
    headers = {
       'Authorization': f'Bearer {API_KEY}',
       'X-Microsoft-OutputFormat': 'riff-16khz-16bit-mono-pcm',
       'Content-Type': 'application/ssml+xml'
    }

    response = requests.request("POST", url, headers=headers, data=payload)

    # 检查响应状态
    if response.status_code != 200:
        raise Exception(f"Azure TTS API request failed with status {response.status_code}: {response.text}")
    
    # 检查响应内容类型
    content_type = response.headers.get('Content-Type', '')
    if 'audio' not in content_type and len(response.content) < 1000:
        # 如果不是音频内容或内容太小，可能是错误响应
        try:
            error_msg = response.text
            raise Exception(f"Azure TTS API returned error: {error_msg}")
        except:
            raise Exception(f"Azure TTS API returned invalid response: {response.content[:200]}")

    with open(save_path, 'wb') as f:
        f.write(response.content)
    print(f"Audio saved to {save_path}")

if __name__ == "__main__":
    azure_tts("Hi! Welcome to VideoLingo!", "test.wav")