import time

import requests


# from main import logger


class SearchAgent:
    def __init__(self, agent_name: str = "bocha"):
        self.agent_name = agent_name.lower()
        self.BOCHA_API_KEY = "sk-f7643f6983654a238c49a7661f0d4712"
        self.rubbish_content_list = ["请登录", "广告", "点击查看", "扫码", "客服", "免费", "投资", "提取码", "下载地址",
                                     "开通会员", "加载中",
                                     "收费文档", "注册", "登录", "试用", "购买", "充值", "优惠", "折扣", "活动", "促销",
                                     "联系客服"]
        # self.rubbish_content_list = []
        self.useful_url_list = ["wikipedia.org", "baike.baidu.com", "zh.wikipedia.org", "zhihu", "zhidao", "souhu",
                                "wangyi", "baidu"]

    def search(self, **kwargs):
        """自动调用对应搜索接口"""
        if self.agent_name == "bocha":
            return self.bocha_search(**kwargs)
        else:
            raise ValueError(f"未知的搜索代理 '{self.agent_name}'")

    def validate_content(self, content) -> bool:
        """
        对于很多国内的搜索结果，她会要求你登录后才能查看全文，或者是一些垃圾内容
        比如说经常搜到一些广告之类的，这种情况是不符合要求的
        需要对搜索结果进行过滤，认定为无效
        :param content:
        :return: True or False
        """
        # logger.info("validating content "+content)
        return not any(rubbish in content for rubbish in self.rubbish_content_list)

    def validate_url(self, url: str) -> bool:
        """
        我们设定了一些有效的网址，比如说维基百科，百度百科，知乎等，可以从中获取到有用的信息
        :param url:
        :return: True or False
        """
        return any(useful in url for useful in self.useful_url_list)

    def filter_content(self, content: str) -> str:
        pass

    def bocha_search(self, query: str, snippet: bool = True, summary: bool = True, freshness: str = "noLimit",
                     count: int = 50, validate_content: bool = True, validate_url: bool = False,
                     max_useful_results: int = 5) -> dict | None:
        """
        使用博查API进行网页搜索，目前api还剩1990次调用，应当足够使用
        :param max_useful_results: 最大的有效结果条数
        :param validate_url: 是否验证URL的有效性
        :param validate_content: 是否验证内容的有效性
        :param snippet: 是否返回简要内容片段
        :param query: 搜索查询字符串
        :param summary: 是否返回摘要
        :param freshness: 结果的新鲜度过滤 (e.g., "day", "week", "month", "noLimit")
        :param count: 返回结果的数量
        :return: 搜索结果的字典，包含标题、摘要、URL等信息
        dict | None:
            若请求成功，返回格式为：
            {
                "<标题或时间戳>": {
                    "snippet": "简要内容片段",
                    "summary": "由模型生成的摘要",
                    "url": "网页链接"
                },
                ...
            }

            若请求失败，返回 None。
        usage:
            results = bocha_search("阿里巴巴2024年的ESG报告", summary=True, freshness="noLimit", count=2)
            if results:
                for title, info in results.items():
                    logger.info(f"标题: {title}")
                    logger.info(f"摘要: {info['summary']}")
                    logger.info(f"链接: {info['url']}")
                    logger.info("-" * 40)
        """

        url = "https://api.bochaai.com/v1/web-search"
        headers = {
            "Authorization": self.BOCHA_API_KEY,
            "Content-Type": "application/json"
        }
        data = {
            "query": query,
            "summary": summary,
            "freshness": freshness,
            "count": count
        }

        try:
            response = requests.post(url, headers=headers, json=data)
        except requests.exceptions.RequestException as e:
            # logger.info(f"[BochaAI] 网络异常: {e}")
            return None

        if response.status_code == 200:
            try:
                search_results = response.json()
                # print(search_results)
                results = {}
                for sr in search_results.get("data", {}).get("webPages", {}).get("value", []):
                    timestamp = str(time.time())
                    name = sr.get("name", timestamp)
                    results[name] = {
                        "snippet": sr.get("snippet", "").replace("\n", " "),
                        "summary": sr.get("summary", "").replace("\n", " "),
                        "url": sr.get("url", "")
                    }
                    if not snippet:
                        results[name].pop("snippet", None)
                    if not summary:
                        results[name].pop("summary", None)
                    # 可能是个垃圾内容，清空
                    if not self.validate_content(results[name]["snippet"]):
                        results.pop(name, None)
                        continue
                    if validate_url and not self.validate_url(results[name]["url"]):
                        results.pop(name, None)
                        continue
                    if validate_content and not self.validate_content(results[name]["summary"]):
                        results.pop(name, None)

                # 如果长度大于5，则只返回前5个
                if len(results) > 5:
                    results = dict(list(results.items())[:5])
                return results

            except Exception as e:
                # logger.info(f"[BochaAI] JSON解析错误: {e}")
                # logger.info(f"原始响应: {response.text}")
                return None
        else:
            # logger.info(f"[BochaAI] 请求失败，状态码: {response.status_code}")
            # logger.info(f"[BochaAI] 响应内容: {response.text}")
            return None
