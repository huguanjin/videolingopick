from ruamel.yaml import YAML
from typing import Any
import os, sys
import threading

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CONFIG_PATH = 'config.yaml'
config_lock = threading.Lock()

yaml = YAML()
yaml.preserve_quotes = True

def load_key(key: str, default: Any = None) -> Any:
    """从配置文件中读取指定键的值，如果不存在则返回默认值"""
    with config_lock:
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as file:
                data = yaml.load(file)

            keys = key.split('.')
            value = data
            for k in keys:
                if isinstance(value, dict) and k in value:
                    value = value[k]
                else:
                    return default
            return value
        except Exception:
            return default

def save_key(key: str, new_value: Any) -> bool:
    """保存或更新配置文件中的值，如果键不存在则创建"""
    with config_lock:
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as file:
                data = yaml.load(file)

            keys = key.split('.')
            current = data
            
            # 创建嵌套的字典结构（如果不存在）
            for k in keys[:-1]:
                if k not in current:
                    current[k] = {}
                elif not isinstance(current[k], dict):
                    current[k] = {}
                current = current[k]
            
            # 更新或创建值
            current[keys[-1]] = new_value
            
            # 保存到文件
            with open(CONFIG_PATH, 'w', encoding='utf-8') as file:
                yaml.dump(data, file)
            return True
        except Exception as e:
            print(f"保存配置时出错: {str(e)}")
            return False

# 为了向后兼容，保留update_key作为save_key的别名
update_key = save_key
        
# basic utils
def get_joiner(language):
    if language in load_key('language_split_with_space'):
        return " "
    elif language in load_key('language_split_without_space'):
        return ""
    else:
        raise ValueError(f"Unsupported language code: {language}")

if __name__ == "__main__":
    print(load_key('language_split_with_space'))
