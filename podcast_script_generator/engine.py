import os
import re
import time
import json
from typing import Dict, Any, Optional, List

try:
    from transformers import AutoModelForCausalLM, AutoTokenizer, TextStreamer
except ImportError:
    print("错误: engine.py 需要 'transformers' 库。请运行 'pip install transformers'")
    raise

# 导入 MCP 基类
from podcast_script_generator.mcp.websearch.base import BaseSearchProvider
from podcast_script_generator.mcp.webparser.base import BaseParserProvider
# 导入角色卡
from personas.models import PersonaCard
# 导入共享工具 (确保您已经创建了 providers/utils.py)
from podcast_script_generator.providers.utils import build_dynamic_system_prompt


# -----------------------------------------------------------------
#  StatsStreamer (保持不变)
# -----------------------------------------------------------------
class StatsStreamer(TextStreamer):
    def __init__(self, tokenizer: AutoTokenizer, start_time: float, **kwargs):
        super().__init__(tokenizer, skip_prompt=True, skip_special_tokens=True, **kwargs)
        self.start_time: float = start_time
        self.first_chunk_time: float | None = None
        self.end_time: float | None = None
        self.full_text: str = ""
        self.token_count: int = 0
        print("\n[StatsStreamer]: 引擎启动流式生成...\n")

    def on_finalized_text(self, text: str, stream_end: bool = False):
        if self.first_chunk_time is None: self.first_chunk_time = time.time()
        print(text, end="", flush=True)
        self.full_text += text
        self.token_count += len(self.tokenizer.encode(text))
        if stream_end:
            self.end_time = time.time()
            print("\n\n[StatsStreamer]: ...流式生成结束。")

    def get_stats(self) -> Dict[str, Any]:
        if self.first_chunk_time is None or self.end_time is None:
            return {"error": "Generation failed", "total_time_ms": (time.time() - self.start_time) * 1000}
        first_token_latency_ms = (self.first_chunk_time - self.start_time) * 1000
        total_generation_time_sec = self.end_time - self.start_time
        pure_generation_time_sec = self.end_time - self.first_chunk_time
        total_chars = len(self.full_text)
        tokens_per_sec = self.token_count / total_generation_time_sec
        avg_token_time_ms = (total_generation_time_sec * 1000) / self.token_count if self.token_count > 0 else 0
        stats = {
            "first_token_latency_ms": round(first_token_latency_ms, 2),
            "total_generation_time_sec": round(total_generation_time_sec, 2),
            "pure_generation_time_sec": round(pure_generation_time_sec, 2),
            "total_characters": total_chars,
            "total_tokens": self.token_count,
            "tokens_per_sec": round(tokens_per_sec, 2),
            "avg_token_time_ms": round(avg_token_time_ms, 2)
        }
        print("\n----- 统计 (StatsStreamer) -----")
        print(f"  首 Token 延迟: {stats['first_token_latency_ms']:.1f} ms")
        print(f"  总生成时间: {stats['total_generation_time_sec']:.2f} s")
        print(f"  总 Token 数: {stats['total_tokens']}")
        print(f"  生成速度: {stats['tokens_per_sec']:.1f} Token/s")
        print("-----------------------------------")
        return stats


class PodcastGenerator:
    """
    播客生成“引擎”。
    此类负责实际的模型加载、上下文管理和文本生成逻辑。
    """

    def __init__(self,
                 model_name_or_path: str,
                 device="auto"):
        """
        初始化播客生成器 (引擎)
        """
        print(f"[PodcastGenerator]: 正在从 {model_name_or_path} 加载模型...")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name_or_path, trust_remote_code=True)
        self.model = AutoModelForCausalLM.from_pretrained(model_name_or_path, device_map=device, trust_remote_code=True)

        # 尝试获取模型的最大上下文长度 (通常在 config 中，如果没有则默认 4096)
        self.model_max_length = getattr(self.model.config, "max_position_embeddings", 4096)
        print(f"[PodcastGenerator]: 模型加载完毕 (上下文限制: {self.model_max_length})。")

    def _manage_context(self, text: str, reserved_tokens: int = 1500) -> str:
        """
        (新增) 智能上下文管理。
        如果参考资料过长，它会自动截断中间部分，保留头部和尾部。
        reserved_tokens: 为 System Prompt, User Prompt 和 模型的生成 预留的空间。
        """
        if not text:
            return ""

        # 计算当前文本的 Token 数
        tokens = self.tokenizer.encode(text, add_special_tokens=False)
        current_len = len(tokens)

        # 计算可用空间
        available_len = self.model_max_length - reserved_tokens

        if current_len <= available_len:
            return text

        print(f"[PodcastGenerator]: ⚠️ 参考资料过长 ({current_len} tokens > 可用 {available_len})，正在智能截断...")

        # 截断策略：保留 前 60% 和 后 40% 的可用空间 (通常开头和结尾包含关键信息)
        keep_head = int(available_len * 0.6)
        keep_tail = int(available_len * 0.4)

        head_tokens = tokens[:keep_head]
        tail_tokens = tokens[-keep_tail:]

        truncated_text = self.tokenizer.decode(
            head_tokens) + "\n\n...[内容过长，中间详细部分已为了适应上下文而省略]...\n\n" + self.tokenizer.decode(
            tail_tokens)

        return truncated_text

    def generate_text(self,
                      system_prompt: str,
                      user_prompt: str,
                      max_new_tokens: int = 1024) -> str:
        """
        通用文本生成方法。
        用于生成 开头(Intro) 和 结尾(Outro) 等单段内容。
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        print(f"[PodcastGenerator]: 正在生成单段文本 (Intro/Outro)...")

        tokenized_chat = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_tensors="pt"
        )
        tokenized_chat = tokenized_chat.to(self.model.device)

        # 使用简单的非流式生成，或者您可以复用 StatsStreamer 但不统计
        outputs = self.model.generate(
            tokenized_chat,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=0.7
        )

        generated_ids = outputs[0][tokenized_chat.shape[-1]:]
        output_text = self.tokenizer.decode(generated_ids, skip_special_tokens=True)

        # 清理可能的 <think> 标签 (如果模型输出了思考过程)
        answer_match = re.search(r'<answer>(.*?)</answer>', output_text, re.DOTALL)
        if answer_match:
            return answer_match.group(1).strip()

        # 如果没有 answer 标签，尝试移除 think 标签
        clean_text = re.sub(r'<think>.*?</think>', '', output_text, flags=re.DOTALL).strip()
        return clean_text


    def generate_podcast(self,
                         broadcast_title: str,
                         user_prompt: str,
                         personas: List[PersonaCard],
                         emotions: List[str],
                         max_new_tokens: int = 2048,
                         reference_text: str = "",  # <-- (接收参考资料)
                         search_provider: Optional[BaseSearchProvider] = None,
                         parser_provider: Optional[BaseParserProvider] = None,
                         enable_thinking=False) -> Dict[str, Any]:
        """
        生成播客内容 (引擎的核心方法)
        已增强：支持参考资料注入、上下文截断和深度分析指令。
        """

        # 1. 处理参考资料 (搜索 + 注入的文本)
        search_contexts = []

        # 如果有搜索工具，先执行搜索 (作为对 reference_text 的补充)
        if search_provider:
            print(f"[PodcastGenerator]: 正在为 '{broadcast_title}' 进行联网搜索...")
            search_results = search_provider.search(query=broadcast_title, summary=True, num_results=2)
            if search_results:
                search_text_block = "\n=== 联网搜索补充资料 ===\n"
                urls_to_parse = []
                for search_title, search_result in search_results.items():
                    snippet = search_result.get("snippet", "")
                    summary = search_result.get("summary", "")
                    url = search_result.get("url", "")
                    search_contexts.append({"title": search_title, "snippet": snippet, "summary": summary, "url": url})

                    search_text_block += f"- 来源: {search_title}\n  摘要: {summary}\n  片段: {snippet}\n\n"
                    if url: urls_to_parse.append(url)

                # 将搜索结果拼接到 reference_text
                reference_text += search_text_block

                # 网页解析 (如果启用)
                if parser_provider and urls_to_parse:
                    url_to_summarize = urls_to_parse[0]  # 只深入解析第一个，防止过长
                    try:
                        print(f"[PodcastGenerator]: 正在深入阅读网页: {url_to_summarize}")
                        full_page_summary = parser_provider.summarize_url(url_to_summarize)
                        if full_page_summary:
                            reference_text += f"\n=== 网页深度解析 ({url_to_summarize}) ===\n{full_page_summary}\n"
                            search_contexts.append({"parsed_url": url_to_summarize, "full_summary": full_page_summary})
                    except Exception as e:
                        print(f"[PodcastGenerator]: WebParser 失败: {e}")

        # 2. (关键) 上下文截断
        # 我们预留 max_new_tokens (生成用) + 500 (System Prompt) = 约 2500 token
        processed_reference = self._manage_context(reference_text, reserved_tokens=max_new_tokens + 500)

        # 3. 构建 Prompt (深度分析版)
        dynamic_system_prompt = build_dynamic_system_prompt(personas, emotions)

        final_user_message = f"请根据标题《{broadcast_title}》生成播客内容。"

        if processed_reference:
            final_user_message += f"\n\n=== 核心参考资料 (必须基于此内容) ===\n{processed_reference}\n==========================\n"
            final_user_message += (
                "\n【重要指令：深度分析模式】\n"
                "1. 事实核查：请勿凭空捏造。对话内容必须主要基于上述“核心参考资料”中的事实和数据。\n"
                "2. 深度挖掘：在 <think> 思考阶段，请先提取资料中的关键论点、数据支撑和潜在争议。\n"
                "3. 见解独到：不要只罗列事实。通过角色间的辩论、追问，挖掘事实背后的逻辑、原因和未来影响。\n"
                "4. 通俗化：如果参考资料是专业的（如PDF/论文），请将其转化为通俗易懂、生动有趣的口语表达。\n"
            )
        else:
            final_user_message += "\n(未提供参考资料，请基于你的训练知识进行创作，但要保持逻辑严密。)\n"

        final_user_message += f"\n用户额外要求: {user_prompt}"

        messages = [
            {"role": "system", "content": dynamic_system_prompt},
            {"role": "user", "content": final_user_message},
        ]

        # 4. 开始生成
        print("[PodcastGenerator]: 正在 Tokenize...")
        tokenized_chat = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_tensors="pt"
        )
        tokenized_chat = tokenized_chat.to(self.model.device)

        start_time = time.time()
        streamer = StatsStreamer(tokenizer=self.tokenizer, start_time=start_time)

        self.model.generate(
            tokenized_chat,
            max_new_tokens=max_new_tokens,
            streamer=streamer,
            do_sample=True,
            temperature=0.7
        )

        # 5. 解析与保存
        output_text = streamer.full_text
        stats = streamer.get_stats()

        # 提取 thinking 和 answer
        think_pattern = r'<think>(.*?)</think>'
        answer_pattern = r'<answer>(.*?)</answer>'
        think_matches = re.findall(think_pattern, output_text, re.DOTALL)
        answer_matches = re.findall(answer_pattern, output_text, re.DOTALL)

        think_content = think_matches[0].strip() if think_matches else ""

        if answer_matches:
            answer_content = answer_matches[-1].strip()
        elif think_content:
            # 如果有 think 但没 answer 标签，取 think 后的所有内容
            answer_content = output_text.split("</think>")[-1].strip()
        else:
            answer_content = output_text

        answer_content = re.sub(r'</?answer>', '', answer_content).strip()

        # 保存结果 (包含截断后的参考资料，方便 Debug)
        personas_dict = [card.__dict__ for card in personas]
        result_dict = {
            "title": broadcast_title,
            "user_prompt": user_prompt,
            "reference_text_used": processed_reference,  # 保存实际喂给模型的资料
            "personas": personas_dict,
            "allowed_emotions": emotions,
            "thinking": think_content,
            "answer": answer_content,
            "generation_timestamp": time.time(),
            "model_prompt_messages": messages,
            "search_contexts": search_contexts,
            "statistics": stats
        }

        output_dir = "output/scripts"
        os.makedirs(output_dir, exist_ok=True)
        safe_title = re.sub(r'[^\w\-_ .]', '_', broadcast_title)[:50].strip() or "untitled"
        timestamp = int(time.time())
        filename = f"{timestamp}_{safe_title}.json"
        filepath = os.path.join(output_dir, filename)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(result_dict, f, ensure_ascii=False, indent=4)
            print(f"[PodcastGenerator]: 结果日志已保存到 {filepath}")
        except Exception as e:
            print(f"❌ [PodcastGenerator]: 无法将结果写入文件 {filepath}: {e}")

        return {
            "title": broadcast_title,
            "thinking": think_content,
            "answer": answer_content
        }
