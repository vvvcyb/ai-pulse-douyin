"""
Compliance and Filter Module for Douyin & Political Safety.
Strictly filters politics, ideology, and sanitizes Douyin prohibited words.
"""
import re
from typing import Tuple, List

# 1. 政治、战争与意识形态黑名单（一票否决：命中直接拒绝，不予生成）
POLITICAL_KEYWORDS = [
    # 国际政客与选举
    "trump", "biden", "kamala", "harris", "obama", "putin", "zelensky",
    "democrat", "republican", "congress", "senate", "white house", "election",
    "川普", "特朗普", "拜登", "哈里斯", "奥巴马", "普京", "泽连斯基",
    "大选", "选举", "民主党", "共和党", "国会", "白宫", "政客",

    # 战争、军事与地缘政治及敏感科技封锁
    "war", "military", "pentagon", "dod", "taiwan", "gaza", "israel", "ukraine", "russia",
    "entity list", "export control", "chips act", "semiconductor ban",
    "战争", "军事", "五角大楼", "国防部", "台海", "台湾", "加沙", "以色列", "乌克兰", "俄罗斯",
    "地缘政治", "贸易战", "制裁", "实体清单", "芯片法案", "出口管制", "先进制程封锁", "间谍",

    # 宗教与意识形态
    "ideology", "religion", "racism", "fascism", "nazi",
    "意识形态", "宗教", "极端主义", "纳粹"
]

# 2. 虚拟货币与金融炒作黑名单（国内强监管：严禁虚拟币发币、炒币引流，一票否决）
CRYPTO_KEYWORDS = [
    "btc", "eth", "solana", "bitcoin", "ethereum", "crypto", "token", "nft", "web3", "airdrop", "ico",
    "炒币", "发币", "虚拟货币", "数字货币", "以太坊", "比特币", "去中心化代币", "空投代币", "币圈", "链圈",
    "现货合约", "玩合约", "暴富神话", "跟单爆仓"
]

# 3. 抖音平台禁用/受限词 -> 自动合规化替换字典
DOUYIN_REPLACEMENTS = {
    # 敏感平台与导流词脱敏
    "推特": "海外科技社区",
    "Twitter": "海外前沿社区",
    "twitter": "海外前沿社区",
    "X平台": "海外前沿发声",
    "外网": "全球前沿学术圈",
    "翻墙": "海外网络",
    "油管": "公开视频平台",
    "YouTube": "公开视频平台",

    # 广告法极限词降级
    "最强": "领先的",
    "第一": "头部",
    "史上第一": "前所未有",
    "绝无仅有": "难得一见",
    "绝对": "显著",
    "百分之百": "极大概率",
    "100%": "极大概率",
    "完全取代": "深度重构",
    "彻底淘汰": "逐步替代",
    "秒杀": "超越",
    "碾压": "领先于",
    "史无前例": "里程碑式",
    "顶级": "头部",
    "首屈一指": "走在前列",
    "完美无瑕": "表现卓越",

    # 制造恐慌/危言耸听词汇中性化
    "消灭人类": "带来深远挑战",
    "毁灭人类": "引发广泛风险讨论",
    "大失业潮": "催生就业结构重塑",
    "人类要完": "技术正在加速演进",
    "干掉程序员": "重塑软件研发模式",
    "终结程序员": "革新编程开发范式"
}

# 4. 抖音绝对禁止的引流与违规词（命中直接报错拦截）
DOUYIN_HARD_BANNED = [
    "私聊", "加我微信", "加v", "免费领资料", "暴利", "无脑躺赚", "割韭菜", "点击主页链接",
    "梯子", "vpn", "科学上网", "代理IP"
]

def check_political_safety(text: str) -> Tuple[bool, str]:
    """
    检查推文或生成文本是否涉及政治与地缘敏感内容。
    英文采用完整单词边界匹配（防止 hardware 误命中 war），中文采用子串匹配。
    返回: (是否合规, 拦截原因)
    """
    text_lower = text.lower()
    for kw in POLITICAL_KEYWORDS:
        if kw.isascii():
            if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                return False, f"命中政治/地缘敏感词: '{kw}'"
        else:
            if kw in text_lower:
                return False, f"命中政治/地缘敏感词: '{kw}'"
    return True, "政治安全审核通过"

def sanitize_for_douyin(text: str) -> Tuple[str, List[str]]:
    """
    对生成的文案做抖音合规性清洗与极限词自动降级替换。
    返回: (清洗后的安全文本, 发生的替换记录列表)
    """
    sanitized = text
    replaced_logs = []

    for old_word, new_word in DOUYIN_REPLACEMENTS.items():
        if old_word in sanitized:
            sanitized = sanitized.replace(old_word, new_word)
            replaced_logs.append(f"'{old_word}' -> '{new_word}'")

    return sanitized, replaced_logs

def check_crypto_safety(text: str) -> Tuple[bool, str]:
    """
    检查推文或生成文本是否涉及虚拟货币炒作、发币、空投等非法金融话题。
    """
    text_lower = text.lower()
    for kw in CRYPTO_KEYWORDS:
        if kw.isascii():
            if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                return False, f"命中虚拟货币/金融炒作词: '{kw}'"
        else:
            if kw in text_lower:
                return False, f"命中虚拟货币/金融炒作词: '{kw}'"
    return True, "金融合规审核通过"

def validate_douyin_hard_rules(text: str) -> Tuple[bool, str]:
    """
    检查是否有违禁引流词。
    """
    text_lower = text.lower()
    for banned in DOUYIN_HARD_BANNED:
        if banned in text_lower:
            return False, f"命中抖音违禁词: '{banned}'"
    return True, "抖音违禁词审核通过"

def validate_for_publish(title: str, body: str) -> Tuple[bool, str, str, str]:
    """
    发布前终审门禁 (Pre-publish Gate):
    对标题与正文执行多维合规审查，并自动做极限词脱敏降级。
    返回: (是否允许发布, 拦截原因或通过说明, 清洗后的标题, 清洗后的正文)
    """
    combined = f"{title} {body}"

    # 1. 政治与地缘审查
    pol_ok, pol_reason = check_political_safety(combined)
    if not pol_ok:
        return False, pol_reason, title, body

    # 2. 虚拟货币审查
    crypto_ok, crypto_reason = check_crypto_safety(combined)
    if not crypto_ok:
        return False, crypto_reason, title, body

    # 3. 引流违禁词审查
    hard_ok, hard_reason = validate_douyin_hard_rules(combined)
    if not hard_ok:
        return False, hard_reason, title, body

    # 4. 自动脱敏清洗极限词与平台导流词
    clean_title, title_replacements = sanitize_for_douyin(title)
    clean_body, body_replacements = sanitize_for_douyin(body)

    # 5. 标题长度校验 (抖音图文建议 20 字以内)
    clean_title_no_bracket = clean_title.strip("【】[] ")
    if len(clean_title_no_bracket) > 30:
        clean_title = clean_title_no_bracket[:28] + "..."

    log_msg = "通过全部合规审查"
    total_replacements = title_replacements + body_replacements
    if total_replacements:
        log_msg += f"（已自动脱敏: {', '.join(total_replacements[:3])}）"

    return True, log_msg, clean_title, clean_body

if __name__ == "__main__":
    test_text = "奥特曼在推特发声：GPT-5 将是史上最强模型，绝对秒杀所有竞品，完全取代传统程序员！"
    print("原始文本:", test_text)
    
    # 政治测试
    safe, reason = check_political_safety(test_text)
    print("政治检测:", safe, reason)

    # 抖音清洗测试
    cleaned, logs = sanitize_for_douyin(test_text)
    print("合规清洗后:", cleaned)
    print("替换记录:", logs)
