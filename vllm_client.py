import json
import re
import time
from typing import AsyncGenerator

import aiohttp

URL = "http://127.0.0.1:8020/v1/chat/completions"
SYS_PROMPT = ("你现在是一位撰稿人，提供播客稿，要使多角色间的互动交流自然，精准呈现真人交流方式（如：能够接梗玩梗、立场冲突、激烈交流、愉快或不愉快的"
              "访谈等交流场景）。应基于指定主题生成有深度、引发思考的播客音频：打造有深度的播客，基于用户指定的主题，生成内容有深度的播客"
              "音频。使播客内容能够助力听众跨越认知和领域门槛，做到有依据、有见地，引发听众的深度思考。")

BODY = {
    "model": "/home/misaka/projects/Hunyuan-1.8B-Instruct",
    "messages": [
        {"role": "system", "content": SYS_PROMPT},
        {"role": "user", "content": ""}
    ],
    "max_tokens": 2048,
    "temperature": 0.7,
    "top_p": 0.6,
    "top_k": 20,
    "repetition_penalty": 1.1,
    "stop_token_ids": [127960],
    "stream": True
}


def get_think_and_answer(theme, length, style, num):
    user_prompt = f"以'{theme}'为主题，撰写一篇中文播客稿，风格{style}，长度在{length}字左右，要求有{num}位播客，注意口语流畅，播客之间可以适当对话互动，注意节目不会邀请主题中的相关人物，仅仅是播客的表达与交流，在每段话前用字母标注是哪位播客的台词，请严格按照 (A)A说的内容 (B)B说的内容 ... 的格式输出，只需要播客说的内容，注意不需要场景、神态、动作、身份等多余信息"
    BODY.get("messages")[1].update({"content": user_prompt})
    return _get_vllm(URL, BODY)


async def _get_vllm(url, body) -> AsyncGenerator[str, None]:
    payload = body
    headers = {"Content-Type": "application/json"}

    text = ""
    rep_id = None
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload, headers=headers) as resp:
            first_token_t = None
            token_cnt = 0
            async for line in resp.content:
                line = line.decode().strip()
                if line.startswith("data: "):
                    chunk = line[6:]
                    if chunk == "[DONE]":
                        break
                    if rep_id is None:
                        rep_id = json.loads(chunk).get("id")
                    delta = json.loads(chunk).get("choices", [{}])[0].get("delta", {}).get("content", "")
                    if delta:
                        if first_token_t is None:
                            first_token_t = time.time()
                        text += delta
                        token_cnt += len(delta)  # 字符级计数（可换 split）
                        print(delta, end="", flush=True)
                        yield str({"response_id": rep_id, "end": 0, "token": delta})

            total_t = time.time() - first_token_t
            print(f"\n----- 统计 -----")
            print(f"首 token 延迟：{(first_token_t - time.time() + total_t) * 1000:.1f} ms")
            print(f"输出速度：{token_cnt / total_t:.1f} 字符/s")

    think_match = re.search(r'<think>(.*?)</think>', text, re.DOTALL)
    answer_match = re.search(r'<answer>(.*?)</answer>', text, re.DOTALL)

    think_text = think_match.group(1).strip() if think_match else ""
    answer_text = answer_match.group(1).strip() if answer_match else ""

    yield str({"response_id": rep_id, "end": 1, "think": think_text, "answer": answer_text})
