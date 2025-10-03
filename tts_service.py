import json
import logging
import re
from enum import Enum
from pathlib import Path
from typing import AsyncGenerator

from gradio_client import Client as GradIOClient, handle_file
from kafka import KafkaConsumer

logger = logging.getLogger(__name__)
URL = "http://127.0.0.1:7860/"
client = GradIOClient(URL)
consumer = KafkaConsumer('test_data', bootstrap_servers=['192.168.1.151:9092'])
SEG_PATTERN = re.compile(r'\n([A-Z]):')


class EmoControlMethod(str, Enum):
    SAME = "与音色参考音频相同",
    ANOTHER = "使用情感参考音频",
    VECTOR = "使用情感向量控制"


def _gen_single(content: str,
                emo_control_method: EmoControlMethod,
                emo: list,
                voice_path: Path,
                ) -> str | None:
    try:
        result = client.predict(
            emo_control_method=emo_control_method.value,
            prompt=handle_file(voice_path),
            text=content,
            emo_ref_path=handle_file(voice_path),
            emo_weight=0.65,
            vec1=emo[0],
            vec2=emo[1],
            vec3=emo[2],
            vec4=emo[3],
            vec5=emo[4],
            vec6=emo[5],
            vec7=emo[6],
            vec8=emo[7],
            emo_text="",
            emo_random=False,
            max_text_tokens_per_segment=120,
            param_16=True,  # do same
            param_17=0.8,   # top_p
            param_18=30,    # top_k
            param_19=0.8,   # temperature
            param_20=0,     # length_penalty
            param_21=3,     # num_beams
            param_22=10,    # repetition_penalty
            param_23=1500,  # max_mel_tokens
            api_name="/gen_single"
        )  # dict
        # {'visible': True,
        # 'value': '/tmp/gradio/9c5d8c89a3220c92c38337d9f67415deca808513a912de497c6dfd90c0c8e57e/spk_1759466656.wav',
        # '__type__': 'update'}
        logger.info(result)
        return result.get("value")
    except Exception as e:
        logger.error(e)

async def generate_speech(podcasts: list) -> AsyncGenerator[str, None]:
    """对Kafka中的文本分段，然后生成语音"""
    try:
        buffer = ""
        current_speaker: str | None = None

        async for msg in consumer:
            delta = json.loads(msg.value.decode('utf-8'))
            buffer += delta
            while True:
                m = SEG_PATTERN.search(buffer)
                if not m:
                    break
                speaker = m.group(1)
                head, buffer = buffer[:m.start()], buffer[m.end():]
                # 处理上一段
                if current_speaker and head.strip():
                    podcast = podcasts[ord(current_speaker) - ord('A')]
                    emo_control_method = podcast.get("emo_control_method")
                    emo = podcast.get("emo")
                    voice_path = podcast.get("voice_path")
                    wav_path = _gen_single(buffer, emo_control_method, emo, voice_path)
                    if wav_path:
                        yield wav_path
                current_speaker = speaker
        # 处理最后一段
        if current_speaker and buffer.strip():
            podcast = podcasts[ord(current_speaker) - ord('A')]
            emo_control_method = podcast.get("emo_control_method")
            emo = podcast.get("emo")
            voice_path = podcast.get("voice_path")
            wav_path = _gen_single(buffer, emo_control_method, emo, voice_path)
            if wav_path:
                yield wav_path
    except Exception as e:
        logger.error(e)
