from abc import ABC, abstractmethod


class BaseParserProvider(ABC):
    """
    所有网页解析/摘要 Provider 必须继承的抽象基类。
    """

    @abstractmethod
    def summarize_url(self, url: str) -> str:
        """
        接收一个 URL，返回该 URL 页面的摘要。

        参数:
            url (str): 要总结的网页 URL。

        返回:
            str: 总结后的文本。
        """
        pass
