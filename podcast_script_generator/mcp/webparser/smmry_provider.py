import requests
import os
from typing import Optional

# 导入新的基类
from podcast_script_generator.mcp.webparser.base import BaseParserProvider


class SmmryProvider(BaseParserProvider):
    """
    使用 SMMRY API 来解析和总结 URL。
    """

    def __init__(self, api_key: Optional[str] = None, sentence_count: int = 7):
        """
        初始化 SMMRY 提供者。

        参数:
            api_key (str): 您的 SMMRY API 密钥。
            sentence_count (int): 摘要应包含的句子数量。
        """
        # (我们假设 API Key 存在环境变量中，或者您可以硬编码)
        self.api_key = api_key or os.environ.get("SMMRY_API_KEY")
        if not self.api_key:
            print("❌ [SmmryProvider]: SMMRY_API_KEY 未找到。")
            # 允许在没有密钥的情况下初始化，但在调用时会失败

        self.api_url = "https://api.smmry.com/"
        self.default_length = sentence_count
        print("[SmmryProvider]: SMMRY 网页总结工具已初始化。")

    def summarize_url(self, url: str) -> str:
        """
        实现基类的 summarize_url 方法。
        """
        if not self.api_key:
            raise ValueError("SMMRYProvider 无法工作，因为 SMMRY_API_KEY 未设置。")

        print(f"[SmmryProvider]: 正在请求总结 URL: {url[:50]}...")

        params = {
            "SM_API_KEY": self.api_key,
            "SM_URL": url,
            "SM_LENGTH": self.default_length  # 总结为 7 句话
        }

        try:
            response = requests.get(self.api_url, params=params, timeout=20)
            response.raise_for_status()  # 检查 HTTP 错误
            data = response.json()

            # 检查 SMMRY API 特有的错误
            if "sm_api_error" in data:
                print(f"❌ [SmmryProvider]: SMMRY API 返回错误: {data['sm_api_message']}")
                raise RuntimeError(f"SMMRY API Error: {data['sm_api_message']}")

            summary = data.get("sm_api_content", "")
            if summary:
                print("[SmmryProvider]: 成功获取摘要。")
            else:
                print("[SmmryProvider]: 摘要为空。")

            return summary.replace("[BREAK]", "\n")  # (SMMRY 使用 [BREAK])

        except requests.exceptions.RequestException as e:
            print(f"❌ [SmmryProvider]: 请求 SMMRY API 失败: {e}")
            raise
