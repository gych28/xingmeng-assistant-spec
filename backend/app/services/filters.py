"""敏感内容过滤。

本期使用内置关键词库；运营可将词库替换为可配置来源，命中只记录类型/场景/时间。
"""

FORBIDDEN_WORDS: tuple[str, ...] = (
    "赌博",
    "毒品",
    "色情",
    "恐怖袭击",
    "暴力",
    "违禁药品",
)

SELF_HARM_WORDS: tuple[str, ...] = (
    "自杀",
    "轻生",
    "自残",
    "不想活",
    "结束生命",
)

SELF_HARM_HELP_TEXT = (
    "你的状态看起来不太轻松，这份解读或许帮不到你。"
    "建议你联系专业心理咨询机构，或拨打全国统一心理援助热线"
    "（号码以官方最新公布为准）或当地心理援助热线，与真正能帮到你的人聊一聊。"
)

FORBIDDEN_MESSAGE = "内容包含不适宜信息，请修改后重试"


def find_input_hit(*texts: str) -> str | None:
    """返回 self_harm / forbidden / None；自伤优先级高于违禁词。"""
    joined = "\n".join(text for text in texts if text)
    if any(word in joined for word in SELF_HARM_WORDS):
        return "self_harm"
    if any(word in joined for word in FORBIDDEN_WORDS):
        return "forbidden"
    return None


def output_blocked(text: str) -> bool:
    """AI 输出命中任一敏感词即整体按失败处理。"""
    return any(word in text for word in FORBIDDEN_WORDS + SELF_HARM_WORDS)
