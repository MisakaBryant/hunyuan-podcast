#!/usr/bin/env python3
"""
伪 vLLM 测试桩
POST /v1/completions  流式返回一段固定文字
兼容字段: model/prompt/max_tokens/temperature/top_p/stream...
"""
import json
import random
import time
from typing import List

from fastapi import FastAPI
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

app = FastAPI(title="FakeVLLM", version="0.1.0")
txt = """<think>
</think>
<answer>
A: 两位大佬——特朗普和马斯克——最近状态都挺有意思啊。听说特朗普在参议院又赢了关键辩论，马斯克刚给SpaceX发了火箭发射成功的视频，你们怎么看各自近期的“人设”变化？  

A: （拍桌子）哎呦我去，这俩人最近可真是“反套路”！特朗普最近不是在推特上怼那些“粉红党”吗？说什么“边境墙不够高，得加钱”，结果转头就给共和党老对手送了个“基建法案”的大礼包——说是要建“美国工厂”，把中国工厂“赶跑”。我看这就是典型的“政治表演”：一边喊着“保护美国”，一边把利益往自家人兜里塞。（突然笑）对了，前几天他还在国会和拜登扯“通胀”，说“我们忍了二十年”，我翻了翻他的通话记录，好像连自己去年发工资的时间都没记清——这算不算“政治素人”？  

A: （放下手机，皱眉）特朗普这波操作确实让人摸不着头脑。但马斯克呢？他倒好，SpaceX刚宣布星舰“猎户座”进入轨道测试阶段，马斯克在推特上发了一句：“我们离火星近了一步。” 我翻了下他的财务报告，发现他最近在疯狂烧钱——SpaceX今年烧了27亿美元，特斯拉那边新工厂也在建，连NASA的阿尔忒弥斯计划都被他“牵涉”了。他说“我不是在搞科幻，是在搞现实”，可我总觉得像在“造神话”。  

A: 那你们私下聊过吗？比如马斯克会不会吐槽特朗普的政策？  

A: （突然激动）我上周在拉斯维加斯碰到马斯克，他盯着我手里的《华尔街日报》看了半小时，最后说：“老兄，你说的‘美国优先’，听起来像在说‘我当总统时搞的那些烂事’。” 马斯克最近在推特上骂特朗普“疯子”，说他“把医保砍成废铁”，我还偷偷查了，确实有报道说特朗普否决了医保法案。但马斯克又说，“他的目的是为了选票——就像我当年为了特斯拉股价，愿意把所有精力押在电动车上。” 原来两人在“政治合法性”和“商业价值”上能吵得面红耳赤。  

A: （摇头）但我觉得他们都在“借势”。特朗普靠的是“民粹主义”——把普通人的焦虑包装成“爱国”，马斯克靠的是“技术狂热”——把人类的太空梦变成“可实现的奇迹”。就像前几年特朗普说“我赢了”，马斯克说“我赢了”，本质上都是用自己的方式证明“我能改变世界”。  

A: 可问题是，这种“赢”真的能持久吗？  

A: （叹气）特朗普的“赢”靠的是短期情绪——他每次演讲都能把“白人至上”“反全球化”挂在嘴边，但美国的经济数据不会骗人，他最近连阿富汗战争都快撑不住了。马斯克的“赢”靠的是技术突破——SpaceX的星舰要是真能降低太空运输成本，那可能就是下一个石油革命；特斯拉要是能实现“零排放”，说不定能改写能源格局。但现在呢？马斯克还在烧钱，特朗普还在被骂“骗子”——可谁又不想“赢”呢？  

A: 不管怎样，两位都活成了“反传统”的符号。特朗普代表了“政治回归本质”，马斯克代表了“科技突破边界”。或许这就是他们的魅力——让普通人觉得“他能行”，然后跟着他一起期待。  

A: 你觉得他们未来会继续这样“对抗”下去吗？  

A: （笑）对抗？可能吧。但更可能的是，他们会互相借鉴。比如特朗普的“强硬”能让马斯克更敢冒险，马斯克的“理想主义”能让特朗普少点虚张声势。就像前几年两人合作搞“星链”卫星互联网——虽然最后没落地，但至少证明“政治+科技”能产生化学反应。  

A: 或许吧。不管怎样，这两位的故事告诉我们：真正的“影响力”，从来不是靠嘴炮，而是靠“改变”——哪怕改变的方向不一样。  

A: 那最后想问问，你们觉得公众人物该保持“真实”还是“完美”？  

A: （摊手）真实吧。你看，要是特朗普把“美国优先”说得明明白白，马斯克把“火星移民”讲得明明白白，可能哪有什么“人设”之争。但问题是——要是太完美，反而没人信了。就像马斯克，要是他承认“我在烧钱”，可能没人会支持他；特朗普要是承认“我犯过错”，可能没人会给他机会。  

A: （点头）所以，最好的“真实”是“不完美的真实”——承认自己的局限，但依然相信自己能改变什么。  

A: 嗯，这话说得太到位了。两位大佬的故事，大概就是“不完美的真实”最生动的注脚。  

（背景音：轻快的爵士乐渐弱）"""


class CompletionReq(BaseModel):
    model: str = "fake-model"
    prompt: str = ""
    max_tokens: int = 128
    temperature: float = 0.7
    top_p: float = 1.0
    stream: bool = True
    echo: bool = False
    stop: List[str] = Field(default_factory=list)


def generate_events(req: CompletionReq):
    """
    模拟流式输出：把一段固定文本切成单词，逐个 yield
    """
    fake_text = txt
    words = [fake_text[i:i+5] for i in range(0, len(fake_text), 5)]
    # 模拟首包延迟
    time.sleep(random.uniform(0.01, 0.05))

    for i, word in enumerate(words):
        # 最后一个 token 多给个结束标记
        finish_reason = "stop" if i == len(words) - 1 else None
        delta = {"content": word if i else word}
        chunk = {
            "id": f"cmpl-fake-{random.randint(0, 99999):05d}",
            "object": "text_completion",
            "created": int(time.time()),
            "model": req.model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        yield {"data": json.dumps(chunk)}
        time.sleep(random.uniform(0.08, 0.18))   # 模拟推理间隔

    # 开/闭包惯例：最后 yield [DONE]
    yield {"data": "[DONE]"}


@app.post("/v1/chat/completions")
async def completions(req: CompletionReq):
    if req.stream:
        return EventSourceResponse(generate_events(req))
    else:
        # 非流式一次性返回
        text = txt
        return {
            "id": f"cmpl-fake-{random.randint(0, 99999):05d}",
            "object": "text_completion",
            "created": int(time.time()),
            "model": req.model,
            "choices": [{"index": 0, "text": text, "finish_reason": "stop"}],
        }


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8020)