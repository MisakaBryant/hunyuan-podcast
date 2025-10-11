import logging
import os
import requests
from bs4 import BeautifulSoup
import PyPDF2
import docx
import markdown2


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
def process_input(user_input):
    """
    处理用户输入，根据输入类型（字符串、URL、文件路径）执行相应操作。
    返回解析后的内容。
    """
    # --- 1. 检查输入是否为 URL ---
    if user_input.startswith('http://') or user_input.startswith('https://'):
        # print("--- 输入为 URL，正在解析网页内容 ---\n")
        logger.info("--- 输入为 URL，正在解析网页内容 ---\n")
        try:
            response = requests.get(user_input, headers={'User-Agent': 'Mozilla/5.0'})
            response.raise_for_status()  # 如果请求失败则抛出异常
            soup = BeautifulSoup(response.text, 'html.parser')

            # 移除脚本和样式标签
            for script_or_style in soup(['script', 'style']):
                script_or_style.decompose()

            # 获取纯文本内容
            text = soup.get_text()

            # 清理文本，将多个换行符合并为一个
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)
            return text

        except requests.exceptions.RequestException as e:
            logger.error(f"错误：无法获取网页内容。 {e}")
            return f"错误：无法获取网页内容。 {e}"
        except Exception as e:
            logger.error(f"解析网页时发生未知错误: {e}")
            return f"解析网页时发生未知错误: {e}"

    # --- 2. 检查输入是否为文件路径 ---
    elif os.path.exists(user_input):
        # print(f"--- 输入为文件路径，正在读取 '{user_input}' ---\n")
        logger.info(f"--- 输入为文件路径，正在读取 '{user_input}' ---\n")
        try:
            # 根据文件扩展名选择合适的处理函数
            file_extension = os.path.splitext(user_input)[1].lower()

            if file_extension == '.txt':
                with open(user_input, 'r', encoding='utf-8') as f:
                    return f.read()

            elif file_extension == '.pdf':
                with open(user_input, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    text = ""
                    for page in reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                    return text

            elif file_extension == '.md':
                with open(user_input, 'r', encoding='utf-8') as f:
                    md_content = f.read()
                    # 将 Markdown 转换为 HTML，然后提取纯文本
                    html = markdown2.markdown(md_content)
                    soup = BeautifulSoup(html, 'html.parser')
                    return soup.get_text()

            elif file_extension == '.docx':
                doc = docx.Document(user_input)
                full_text = []
                for para in doc.paragraphs:
                    full_text.append(para.text)
                return '\n'.join(full_text)

            else:
                logger.error(f"错误：不支持的文件格式 '{file_extension}'。")
                return f"错误：不支持的文件格式 '{file_extension}'。\n目前支持 .txt, .pdf, .md, .docx 文件。"

        except Exception as e:
            logger.error(f"读取文件时发生错误: {e}")
            return f"读取文件时发生错误: {e}"

    # --- 3. 如果既不是 URL 也不是文件路径，则视为普通字符串 ---
    else:
        # print("--- 输入为普通字符串，直接输出 ---\n")
        logger.info("--- 输入为普通字符串，直接输出 ---\n")
        return user_input


if __name__ == "__main__":
    # 获取用户输入
    user_input = input("请输入一段字符串、一个URL或一个文件路径: ")
    result = process_input(user_input)
    print(result)
    # print(os.path.exists(user_input))