import requests
import time
from typing import Dict, Optional

def check_proxy(ip: str, port: int, username: str, password: str) -> Dict:
    """
    Проверяет работоспособность SOCKS5 прокси.
    
    Returns:
        dict: {
            "status": "working" | "failed",
            "response_time": float (в секундах),
            "error": str | None
        }
    """
    proxy_url = f"socks5://{username}:{password}@{ip}:{port}"
    proxies = {
        "http": proxy_url,
        "https": proxy_url
    }
    
    test_url = "http://httpbin.org/ip"
    timeout = 10
    
    try:
        start_time = time.time()
        response = requests.get(
            test_url,
            proxies=proxies,
            timeout=timeout,
            allow_redirects=True
        )
        response_time = time.time() - start_time
        
        if response.status_code == 200:
            return {
                "status": "working",
                "response_time": round(response_time, 2),
                "error": None
            }
        else:
            return {
                "status": "failed",
                "response_time": round(response_time, 2),
                "error": f"HTTP {response.status_code}"
            }
    except requests.exceptions.Timeout:
        return {
            "status": "failed",
            "response_time": timeout,
            "error": "Timeout: прокси не отвечает"
        }
    except requests.exceptions.ProxyError as e:
        return {
            "status": "failed",
            "response_time": 0,
            "error": f"Ошибка прокси: {str(e)}"
        }
    except requests.exceptions.ConnectionError as e:
        return {
            "status": "failed",
            "response_time": 0,
            "error": f"Ошибка подключения: {str(e)}"
        }
    except Exception as e:
        return {
            "status": "failed",
            "response_time": 0,
            "error": f"Неизвестная ошибка: {str(e)}"
        }
