import json
import logging
import re
import time

import aiohttp
from kafka import KafkaProducer

from dao.task_dao import get_task, update_task
from dto.prompt import Prompt

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
producer = KafkaProducer(value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                         bootstrap_servers='192.168.1.151:9092')
SEG_PATTERN = re.compile(r'\n([A-Z]):')
ANSWER_START_PATTERN = re.compile(r'<\s*a\s*n\s*s\s*w\s*e\s*r\s*>', re.IGNORECASE)
ANSWER_END_PATTERN = re.compile(r'<\s*/\s*a\s*n\s*s\s*w\s*e\s*r\s*>', re.IGNORECASE)
PARENTHESIS_PATTERN = re.compile(r'\(.*?\)')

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

async def text_generator(task_id):
    prompt_dict = get_task(task_id).prompt
    prompt = Prompt.model_validate(prompt_dict)
    text = ""
    async for data in get_text(prompt.theme, prompt.length, prompt.style, prompt.num):
        if data.get("end") == 1:
            text = data.get("text")
            break
        yield {"event": "text", "data": json.dumps(data)}
    update_task(task_id, text=text)
    yield {"event": "finish", "data": json.dumps({"task_id": task_id, "text": text})}


def get_text(theme, length, style, num):
    user_prompt = f"以'{theme}'为主题，撰写一篇中文播客稿，风格{style}，长度在{length}字左右，要求有{num}位播客，注意口语流畅，播客之间可以适当对话互动，注意节目不会邀请主题中的相关人物，仅仅是播客的表达与交流，在每段话前用字母标注是哪位播客的台词，请严格按照 (A)A说的内容 (B)B说的内容 ... 的格式输出，只需要播客说的内容，注意不需要场景、神态、动作、身份等多余信息"
    BODY.get("messages")[1].update({"content": user_prompt})
    return _get_vllm(URL, BODY)


async def _get_vllm(url, body):
    headers = {"Content-Type": "application/json"}
    rep_id = None
    text = ""
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=body, headers=headers) as resp:
            buffer = ""
            seq = 0
            current_speaker = None
            first_token_t = None
            token_cnt = 0
            is_answer = False
            async for line in resp.content:
                # 解析文字流
                line = line.decode().strip()
                if line.startswith("data: "):
                    chunk = line[6:]
                    if chunk == "[DONE]":
                        break
                    if rep_id is None:
                        rep_id = json.loads(chunk).get("id")
                    delta = json.loads(chunk).get("choices", [{}])[0].get("delta", {}).get("content", "")
                    if delta:
                        # 分片 ( \nX: )
                        buffer += delta
                        # 只对答案分片
                        if not is_answer:
                            m = ANSWER_START_PATTERN.search(buffer)
                            if m:
                                is_answer = True
                                # 去掉<answer>以及之前的内容
                                buffer = buffer[m.end():]
                        if is_answer:
                            m = ANSWER_END_PATTERN.search(buffer)
                            if m:
                                # 去掉</answer>
                                buffer = buffer[:m.start()]
                        while is_answer:
                            m = SEG_PATTERN.search(buffer)
                            if not m:
                                break
                            speaker = m.group(1)
                            head, buffer = buffer[:m.start()], buffer[m.end():]
                            # 上一段写入kafka
                            if current_speaker and head.strip():
                                # 去掉头尾空格和括号内内容
                                head = PARENTHESIS_PATTERN.sub("", head).strip()
                                logger.info(f"Segment {seq}: Speaker {current_speaker}, Text: {head}")
                                producer.send("podcast_text", {"seq": seq, "speaker": current_speaker, "text": head})
                                seq += 1
                            current_speaker = speaker
                        # 统计
                        if first_token_t is None:
                            first_token_t = time.time()
                        token_cnt += len(delta)  # 字符级计数（可换 split）
                        text += delta
                        print(delta, end="", flush=True)
                        yield {"response_id": rep_id, "end": 0, "token": delta}

            # 最后一段写入kafka
            if current_speaker and buffer.strip():
                # 去掉头尾空格和括号内内容
                buffer = PARENTHESIS_PATTERN.sub("", buffer).strip()
                producer.send("podcast_text", {"seq": seq, "speaker": current_speaker, "text": buffer})
            total_t = time.time() - first_token_t
            logger.info("\n----- 统计 -----")
            logger.info(f"首 token 延迟：{(first_token_t - time.time() + total_t) * 1000:.1f} ms")
            logger.info(f"输出速度：{token_cnt / total_t:.1f} 字符/s")

        yield {"response_id": rep_id, "end": 1, "text": text}
