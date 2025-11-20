import os
import time

import requests
from typing import List

from podcast_script_generator.processors.cookies import BAIDU_COOKIE

# 导入处理库 (使用 try-import 避免未安装时直接崩溃)
try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

try:
    from docx import Document
except ImportError:
    Document = None

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

try:
    import trafilatura
except ImportError:
    trafilatura = None

try:
    from DrissionPage import ChromiumPage, ChromiumOptions
except ImportError:
    ChromiumPage = None


# TODO: 网络爬取的代码要改
class InputProcessor:
    """
    多模态输入处理器。
    负责将 PDF, Docx, TXT, URL 转换为 LLM 可读的纯文本。
    """
    def __init__(self):
        pass

    def process_files(self, file_paths: List[str]) -> str:
        """
        处理文件列表，返回合并后的参考文本。
        """
        if not file_paths:
            return ""

        combined_text = ""
        print(f"[InputProcessor]: 开始处理 {len(file_paths)} 个参考文件...")

        for path in file_paths:
            if not path: continue

            content = ""
            filename = os.path.basename(path)
            ext = os.path.splitext(path)[1].lower()

            print(f"   -> 正在读取: {filename}")

            try:
                if ext == ".pdf":
                    content = self._read_pdf(path)
                elif ext in [".docx", ".doc"]:
                    content = self._read_docx(path)
                elif ext in [".txt", ".md", ".py", ".json"]:
                    content = self._read_text(path)
                else:
                    print(f"   [Warning] 不支持的文件格式: {ext} (跳过)")
                    continue
                # 添加分隔符，方便 LLM 区分不同来源
                combined_text += f"\n\n=== 参考资料来源: {filename} ===\n{content}"

            except Exception as e:
                print(f"   ❌ 读取失败 {filename}: {e}")

        return combined_text

    def _read_pdf(self, path: str) -> str:
        if not fitz: return "[System: PyMuPDF library not installed]"
        text = ""
        with fitz.open(path) as doc:
            # 为了节省 token，我们只取前 50 页，或者您可以根据需要调整
            # todo: 这里只能读取前 50 页，后续可以考虑更智能的摘要或选择
            for page in doc[:50]:
                text += page.get_text() + "\n"
        return text

    def _read_docx(self, path: str) -> str:
        if not Document: return "[System: python-docx library not installed]"
        doc = Document(path)
        return "\n".join([para.text for para in doc.paragraphs])

    def _read_text(self, path: str) -> str:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()

    def fetch_url_content(self, url: str) -> str:
        print(f"   -> 正在抓取网页: {url}")

        if not trafilatura:
            return "[System: trafilatura library not installed. pip install trafilatura]"

        # 1. 定义强力伪装头 (针对百度等高防页面)
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive',
            'Referer': 'https://www.baidu.com',
            'Cookie': ''  # 有些时候留空反而比错误的 Cookie 好，如果还不行可能需要手动填入一个百度 Cookie
        }

        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding
            if "网络不给力" in resp.text or "百度安全验证" in resp.text:
                print("   [Info]: 触发百度防护，尝试使用 Cookie 重新请求...")
                # 设置cookie
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
                    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                    'Connection': 'keep-alive',
                    'Referer': 'https://www.baidu.com',
                    'Cookie': BAIDU_COOKIE
                }
                resp = requests.get(url, headers=headers, timeout=15)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding
                if "网络不给力" in resp.text or "百度安全验证" in resp.text:
                    return "[Error: 触发百度防护，使用 Cookie 后仍无法访问该页面。]"

            html_content = resp.text

            # 3. 将下载好的 HTML 喂给 trafilatura 进行智能提取
            # include_comments=False: 去除评论
            # include_tables=True: 保留表格数据
            extract_text = trafilatura.extract(html_content, include_comments=False, include_tables=True)

            if not extract_text:
                # 兜底：如果 trafilatura 没提取到，可能网页是纯 JS 渲染的
                return f"[Error: 网页下载成功，但无法提取正文。该网页可能是纯动态渲染 (SPA)，脚本无法解析。]"

            return f"\n\n=== 参考资料来源: URL ({url}) ===\n{extract_text[:15000]}... (内容已截断)"

        except Exception as e:
            return f"[Error fetching URL: {e}]"

    ### 强制手段，打开浏览器获取内容 (备用方案)
    def open_browser_and_get_content(self):
        pass


if __name__ == "__main__":
    processor = InputProcessor()
    combined_text = processor.fetch_url_content(
        "https://mbd.baidu.com/newspage/data/landingsuper?context=%7B%22nid%22%3A%22news_9736726409516654961%22%7D&n_type=-1&p_from=-1")
    wechat_text = processor.fetch_url_content(
        "https://mp.weixin.qq.com/s/0dMOKRwbFkiXuAsGvN8tKw"
    )
    print("=== 合并后的参考文本预览 ===")
    print("抓取微信材料")
    print(wechat_text[:2000])
    print("抓取百度百家号材料")
    print(combined_text[:2000])  # 只打印前 2000 字符预览
