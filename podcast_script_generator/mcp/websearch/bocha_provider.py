import requests
import time
from typing import Dict, Any, Optional

from podcast_script_generator.mcp.websearch.base import BaseSearchProvider


class BochaProvider(BaseSearchProvider):
    """
    MCP (Mission Critical Plugin) for web search using Bocha API.
    """

    def __init__(self, api_key: str = "sk-f7643f6983654a238c49a7661f0d4712"):
        """
        初始化 Bocha 搜索提供者。
        """
        self.api_key = api_key
        self.api_url = "https://api.bochaai.com/v1/web-search"
        print("[BochaProvider]: Bocha 搜索工具已初始化。")

    def search(self, query: str, summary: bool = True, freshness: str = "noLimit", num_results: int = 2) -> Optional[
        Dict[str, Any]]:
        """
        执行网页搜索。
        (此逻辑直接从您的 PodcastGenerator 中迁移而来)
        """
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        data = {
            "query": query,
            "summary": summary,
            "freshness": freshness,
            "count": num_results
        }

        try:
            response = requests.post(self.api_url, headers=headers, json=data, timeout=10)
            response.raise_for_status()  # 检查HTTP错误
        except requests.exceptions.RequestException as e:
            print(f"[BochaProvider] 请求失败: {e}")
            if e.response is not None:
                print(f"响应内容: {e.response.text}")
            return None

        results = {}
        search_results_data = response.json()
        for search_result in search_results_data.get("data", {}).get("webPages", {}).get("value", []):
            search_item = {"snippet": search_result.get("snippet", "").replace("\n", " "),
                           "summary": search_result.get("summary", "").replace("\n", " "),
                           "url": search_result.get("url", "")}
            results[search_result.get("name", str(time.time()))] = search_item

        return results
