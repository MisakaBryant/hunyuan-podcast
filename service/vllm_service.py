import json
import logging
import re
import time

from kafka import KafkaProducer
from openai import AsyncOpenAI

from core.config import (KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC_TEXT,
                         VLLM_SERVICE_URL, VLLM_MODEL, VLLM_MAX_TOKENS,
                         VLLM_TEMPERATURE, VLLM_TOP_P, VLLM_TOP_K,
                         VLLM_REPETITION_PENALTY, VLLM_STOP_TOKEN_IDS)
from dao.task_dao import get_task, update_task
from dto.prompt import Prompt
from utils.parseInput import process_input
from utils.searchAgent import SearchAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
async_client = AsyncOpenAI(api_key="EMPTY", base_url=VLLM_SERVICE_URL)
producer = KafkaProducer(value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                         bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS)
SEG_PATTERN = re.compile(r'\n([A-Z]):')
ANSWER_START_PATTERN = re.compile(r'<\s*a\s*n\s*s\s*w\s*e\s*r\s*>', re.IGNORECASE)
ANSWER_END_PATTERN = re.compile(r'<\s*/\s*a\s*n\s*s\s*w\s*e\s*r\s*>', re.IGNORECASE)
PARENTHESIS_PATTERN = re.compile(r'[(（].*?[)）]')


async def text_generator(task_id):
    prompt_dict = get_task(task_id).prompt
    prompt = Prompt.model_validate(prompt_dict)
    text = ""
    async for data in get_text(prompt.theme, prompt.style, prompt.num):
        if data.get("end") == 1:
            text = data.get("text")
            break
        yield f"{json.dumps(data)}"
    update_task(task_id, text=text)
    yield f"{json.dumps({'task_id': task_id, 'text': text, 'end': 1})}"


def get_text(theme, style, num, online_search_agent: str | None = "bocha"):
    sys_prompt = (
        f"请你阅读并理解输入文本，要求依据输入文本内容进行扩写，输出{num}个播客主持人交谈的播客音频，要求风格{style}。"
        "要使多角色间的互动交流自然，精准呈现真人交流方式（如：能够接梗玩梗、立场冲突、激烈交流、愉快或不愉快的访谈等交流场景）。"
        "应基于指定主题生成有深度、引发思考的播客音频：打造有深度的播客，基于用户指定的主题，生成内容有深度的播客音频。"
        "使播客内容能够助力听众跨越认知和领域门槛，做到有依据、有见地，引发听众的深度思考。要求播客时长在3-30分钟，即文稿的长度在500字到5000字之间，随内容合理波动。请严格按照A:内容。 B:内容的格式输出")
    user_prompt = process_input(theme)
    user_prompt = "本次播客的主题为: " + user_prompt
    user_prompt += "\n我们获得了一些新的信息，如果对本次播客内容有帮助，可以进行参考："
    # 网页搜索
    if online_search_agent:
        search_agent = SearchAgent(online_search_agent)
        search_results = search_agent.search(query=user_prompt, summary=True)
        if search_results:
            for search_title, search_result in search_results.items():
                snippet = search_result.get("snippet", "")
                summary = search_result.get("summary", "")
                # url = search_result.get("url", "")
                if snippet:
                    user_prompt += f"\n针对本次播客的内容，找到了一份这样的参考资料，其简要介绍如下"
                    user_prompt += f"\n{snippet}"
                if summary:
                    user_prompt += f"\n这个搜索内容的总结如下，可以进行参考：\n{summary}"
                # if url:
                #     user_prompt += f"\n相关链接：{url}"

    # print(user_prompt)

    return _get_vllm(sys_prompt, user_prompt)


async def _get_vllm(sys_prompt, user_prompt):
    rep_id = None
    text = ""
    buffer = ""
    seq = 0
    current_speaker = None
    first_token_t = None
    token_cnt = 0
    is_answer = False

    stream = await async_client.chat.completions.create(
        model=VLLM_MODEL,
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt}
        ],
        max_tokens=VLLM_MAX_TOKENS,
        temperature=VLLM_TEMPERATURE,
        top_p=VLLM_TOP_P,
        extra_body={
            "top_k": VLLM_TOP_K,
            "repetition_penalty": VLLM_REPETITION_PENALTY,
            "stop_token_ids": VLLM_STOP_TOKEN_IDS,
        },
        stream=True
    )

    async for chunk in stream:
        if rep_id is None:
            rep_id = chunk.id
        if chunk.choices:
            delta = chunk.choices[0].delta.content or ""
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
                        producer.send(KAFKA_TOPIC_TEXT, {"seq": seq, "speaker": current_speaker, "text": head, "end": 0})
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
        logger.info(f"Segment {seq}: Speaker {current_speaker}, Text: {buffer}")
        producer.send(KAFKA_TOPIC_TEXT, {"seq": seq, "speaker": current_speaker, "text": buffer, "end": 1})

    total_t = time.time() - first_token_t
    logger.info("\n----- 统计 -----")
    logger.info(f"首 token 延迟：{(first_token_t - time.time() + total_t) * 1000:.1f} ms")
    logger.info(f"输出速度：{token_cnt / total_t:.1f} 字符/s")

    yield {"response_id": rep_id, "end": 1, "text": text}


if __name__ == "__main__":
    get_text("阿里巴巴2024年的ESG报告", "轻松幽默", 2)
