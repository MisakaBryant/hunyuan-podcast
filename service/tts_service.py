import asyncio
import json
import logging
import shutil
from pathlib import Path

from gradio_client import Client as GradIOClient, handle_file
from kafka import KafkaConsumer, TopicPartition

from core.config import (KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC_TEXT,
                        KAFKA_TOPIC_PARTITION, TTS_SERVICE_URL)
from core.kafka_consumer import audio_queue
from dao.task_dao import get_task, update_task
from dto.prompt import EmoControlMethod, Prompt

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
client = GradIOClient(TTS_SERVICE_URL)
consumer = KafkaConsumer(
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    auto_offset_reset='latest'
)
consumer.assign([TopicPartition(KAFKA_TOPIC_TEXT, KAFKA_TOPIC_PARTITION)])


async def audio_generator(task_id):
    logger.info(f"Start generating audio for task {task_id}")
    output_dir = Path("output") / task_id
    output_dir.mkdir(parents=True, exist_ok=True)
    prompt_dict = get_task(task_id).prompt
    prompt = Prompt.model_validate(prompt_dict)
    seq_list = []
    while True:
        segment = await audio_queue.get()   # 异步等数据
        seq = segment["seq"]
        seq_list.append(seq)
        speaker = segment["speaker"]
        text = segment["text"]
        logger.info(f"Segment {seq}: Speaker {speaker}, Text: {text}")
        try:
            tmp_path = await asyncio.to_thread(_gen_wav, prompt.podcast_list, speaker, text)
        except Exception as e:
            logger.error(f"Error in to_thread: {e}")
            raise
        if tmp_path:
            permanent = output_dir / f"{seq}.wav"
            logger.info(f"Writing to {permanent}")
            try:
                await asyncio.to_thread(shutil.copy, tmp_path, permanent)
            except Exception as e:
                logger.error(f"Error copying file: {e}")
                raise
            public_url = f"/output/{task_id}/{seq}.wav"
            yield f"{json.dumps({'seq': seq, 'url': public_url, 'end': 0})}"
        if segment["end"] == 1:
            break

    if seq_list:  # 防止空任务
        try:
            audio_url = await asyncio.create_task(concat_to_whole(task_id, seq_list, output_dir))
        except Exception as e:
            logger.error(f"Error in concat_to_whole: {e}")
            raise
        update_task(task_id, speech=audio_url, done=True)
        yield f"{json.dumps({'task_id': task_id, 'url': audio_url, 'end': 1})}"




def _gen_wav(podcasts: list, current_speaker, content) -> str | None:
    podcast = podcasts[ord(current_speaker) - ord('A')]
    emo_control_method = EmoControlMethod(podcast["emo_control_method"])
    emo = podcast["emo"]
    voice_path = podcast["voice_path"]
    return _gen_single(content, emo_control_method, emo, voice_path)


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
            param_17=0.8,  # top_p
            param_18=30,  # top_k
            param_19=0.8,  # temperature
            param_20=0,  # length_penalty
            param_21=3,  # num_beams
            param_22=10,  # repetition_penalty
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


async def concat_to_whole(task_id: str, seq_list: list[int], out_dir: Path):
    """ffmpeg 零重编码拼接"""
    list_path = out_dir / "list.txt"
    with open(list_path, "w", encoding="utf-8") as f:
        for seq in sorted(seq_list):
            f.write(f"file '{seq}.wav'\n")

    whole_path = out_dir / "speech.wav"
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
        "-c", "copy", str(whole_path)
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate()
    logger.info(stdout)
    if proc.returncode != 0:
        logger.error("concat failed: %s", stderr.decode())
        return ""
    return str(whole_path)