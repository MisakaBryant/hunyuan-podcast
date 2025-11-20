import os
import json
import re
from typing import List, Dict, Any

try:
    from tencentcloud.common import credential
    from tencentcloud.common.profile.client_profile import ClientProfile
    from tencentcloud.common.profile.http_profile import HttpProfile
    from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
    from tencentcloud.hunyuan.v20230901 import hunyuan_client, models
except ImportError:
    print("=" * 50)
    print("❌ 错误: 'tencentcloud-sdk-python-hunyuan' 包未找到。")
    print("请在 .venv 环境中运行 `uv pip install tencentcloud-sdk-python-hunyuan`。")
    print("=" * 50)
    raise

from podcast_script_generator.providers.base import BaseLLMProvider
from podcast_script_generator.models import PodcastScript, ScriptLine
from personas.models import PersonaCard
from podcast_script_generator.providers.utils import build_dynamic_system_prompt, parse_answer_to_segments


class HunyuanOnlineProvider(BaseLLMProvider):
    """
    混元在线 API Provider
    """

    def __init__(self, model: str = "hunyuan-pro"):
        print("✅ [HunyuanOnlineProvider]: 正在初始化...")

        self.model_name = model

        try:
            secret_id = os.getenv("TENCENTCLOUD_SECRET_ID")
            secret_key = os.getenv("TENCENTCLOUD_SECRET_KEY")

            if not secret_id or not secret_key:
                print("❌ [HunyuanOnlineProvider]: 环境变量 TENCENTCLOUD_SECRET_ID 或 TENCENTCLOUD_SECRET_KEY 未设置。")
                print("请在项目根目录的 .env 文件中设置它们。")
                raise ValueError("HunyuanOnlineProvider 需要腾讯云 API 密钥。")

            cred = credential.Credential(secret_id, secret_key)

            httpProfile = HttpProfile()
            httpProfile.endpoint = "hunyuan.tencentcloudapi.com"
            clientProfile = ClientProfile()
            clientProfile.httpProfile = httpProfile

            self.client = hunyuan_client.HunyuanClient(cred, "", clientProfile)

            print(f"   [HunyuanOnlineProvider]: 腾讯云客户端已初始化 (模型: {self.model_name})。")

        except TencentCloudSDKException as err:
            print(f"❌ [HunyuanOnlineProvider]: 初始化腾讯云 SDK 失败: {err}")
            raise
        except Exception as e:
            print(f"❌ [HunyuanOnlineProvider]: 初始化失败: {e}")
            raise

    def _call_hunyuan_api(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        """
        (内部辅助函数) 统一调用 API 的逻辑
        """
        try:
            req = models.ChatCompletionsRequest()
            params = {
                "Model": self.model_name,
                "Messages": messages,
                "Stream": False,
                "TopP": 0.95,
                "Temperature": temperature,
                "EnableThinking": True  # 保持开启思考，虽然对 Monologue 用处不大，但保持一致
            }
            req.from_json_string(json.dumps(params))
            resp = self.client.ChatCompletions(req)
            return resp.Choices[0].Message.Content
        except Exception as e:
            raise e

    def generate_script(self,
                        topic: str,
                        user_prompt: str,
                        tools: Dict[str, Any],
                        personas: List[PersonaCard],
                        emotions: List[str],
                        reference_text: str = ""
                        ) -> PodcastScript:

        print(f"🚀 [HunyuanOnlineProvider]: 正在生成脚本，主题：{topic}")

        # 1. 构建系统提示词
        dynamic_system_prompt = build_dynamic_system_prompt(personas, emotions)

        # --- 【修复 2】防止空字典进入 Messages 列表 ---
        messages = [
            {"Role": "system", "Content": dynamic_system_prompt},
            {"Role": "user", "Content": f"请根据标题《{topic}》生成播客内容。"},
            {"Role": "user", "Content": user_prompt}
        ]

        # 打印调试信息
        print(f"[HunyuanOnlineProvider]: 系统提示词长度: {len(dynamic_system_prompt)} 字符")
        # -------------------------------------------------

        if reference_text:
            # 如果refrerence_text过长，可以考虑截断或摘要
            # if len(reference_text) > 4000:
            #     reference_text = reference_text[:2000] + "\n...\n" + reference_text[-2000:]
            messages.append({"Role": "user", "Content": f"参考资料：\n{reference_text}"})
        # -------------------------------------------------

        # 2. 检查并使用工具
        search_tool = tools.get("web_search")
        parser_tool = tools.get("web_parser")

        if search_tool:
            print(f"[HunyuanOnlineProvider]: 正在为 '{topic}' 进行联网搜索...")
            # 注意：这里假设 search_tool.search 返回正确格式，如果出错可能导致后续问题
            try:
                search_results = search_tool.search(query=topic, summary=True)
                if search_results:
                    urls_to_parse = []
                    for search_title, search_result in search_results.items():
                        summary = search_result.get("summary", "")
                        url = search_result.get("url", "")
                        if summary:
                            messages.append({"Role": "user", "Content": f"搜索结果摘要：\n{summary}"})
                        if url:
                            urls_to_parse.append(url)

                    # 简单的 parser 调用逻辑
                    if parser_tool and urls_to_parse:
                        url_to_summarize = urls_to_parse[0]
                        try:
                            full_page_summary = parser_tool.summarize_url(url_to_summarize)
                            if full_page_summary:
                                messages.append({"Role": "user", "Content": f"相关文章深入摘要：\n{full_page_summary}"})
                        except Exception as e:
                            print(f"[HunyuanOnlineProvider]: WebParser 总结 URL 失败: {e}")
            except Exception as e:
                print(f"[HunyuanOnlineProvider]: 搜索工具调用失败: {e}")

        print("[HunyuanOnlineProvider]: 正在调用混元 API (Script)...")

        # 3. 调用在线 API
        try:
            output_text = self._call_hunyuan_api(messages, temperature=0.3)

            # 提取 answer 和 thinking
            think_match = re.search(r'<think>(.*?)</think>', output_text, re.DOTALL)
            thinking_text = think_match.group(1).strip() if think_match else "(Online API 未返回 <think>)"

            answer_match = re.search(r'<answer[^>]*>(.*?)</answer>', output_text, re.DOTALL)

            if answer_match:
                answer_text = answer_match.group(1).strip()
            else:
                print("[Warning] HunyuanOnlineProvider: 未找到 <answer> 标签，将尝试清理 <think> 标签。")
                answer_text = re.sub(r'<think>.*?</think>', '', output_text, flags=re.DOTALL).strip()

        except TencentCloudSDKException as e:
            print(f"❌ [HunyuanOnlineProvider]: 调用腾讯 API 时出错: {e}")
            return PodcastScript(title=topic,
                                 segments=[ScriptLine(speaker="错误", emotion="悲伤", text=f"API 调用失败: {e}")])
        except Exception as e:
            print(f"❌ [HunyuanOnlineProvider]: 解析 API 响应时出错: {e}")
            return PodcastScript(title=topic,
                                 segments=[ScriptLine(speaker="错误", emotion="悲伤", text=f"API 解析失败: {e}")])

        print(f"    [HunyuanOnlineProvider]: 思考... {thinking_text[:50]}...")
        print(f"    [HunyuanOnlineProvider]: 回答... {answer_text[:50]}...")

        # 4. 解析答案
        segments = parse_answer_to_segments(answer_text, personas)
        print("✅ [HunyuanOnlineProvider]: 脚本解析完毕！")

        return PodcastScript(
            title=topic,
            segments=segments,
            personas=personas,
            metadata={
                "model_key": f"hunyuan-online ({self.model_name})",
                "topic": topic,
                "thinking": thinking_text
            }
        )

    def generate_monologue(self, system_prompt: str, user_prompt: str) -> str:
        """
        生成独白 (Intro/Outro)。
        """
        print("[HunyuanOnlineProvider]: 正在生成独白 (Intro/Outro)...")

        messages = [
            {"Role": "system", "Content": system_prompt},
            {"Role": "user", "Content": user_prompt},
        ]

        try:
            output_text = self._call_hunyuan_api(messages, temperature=0.7)

            # 1. 清理 <answer> 标签
            answer_match = re.search(r'<answer[^>]*>(.*?)</answer>', output_text, re.DOTALL)
            if answer_match:
                output_text = answer_match.group(1).strip()
            else:
                # 清理 <think>
                output_text = re.sub(r'<think>.*?</think>', '', output_text, flags=re.DOTALL).strip()

            # 2. 【新增】清理常见的“礼貌性废话”
            # 匹配模式：以 "好的"、"没问题"、"以下是" 开头，直到出现冒号或换行
            # 例子: "好的，以下是为您生成的结束语：" -> 被删除
            waste_words_pattern = r'^(好的|没问题|当然|Here is|Sure|Okay).*?[:：]\s*'

            # 如果开头匹配到了废话，就替换为空
            output_text = re.sub(waste_words_pattern, '', output_text, count=1, flags=re.IGNORECASE).strip()

            # 3. 【新增】防止模型自己加了引号
            output_text = output_text.strip('"').strip("'")

            return output_text

        except Exception as e:
            print(f"❌ [HunyuanOnlineProvider]: 生成独白失败: {e}")
            return f"(生成失败: {e})"
