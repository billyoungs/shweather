"""shweather 插件后端入口（AgentScope.io / QwenPaw 平台兼容）。

平台 loader 通过 importlib 动态导入本文件并调用 register(api)。
本插件为 Skill 型插件：全部能力由 skills/shweather/SKILL.md 定义，
后端入口仅做平台兼容占位，不承载业务逻辑。
"""

__version__ = "1.4.2"

SKILL_NAME = "shweather"


def register(api):
    """平台兼容占位：Skill 型插件无需注册后端服务。

    平台按 skills/<name>/SKILL.md 发现技能，本函数为加载器契约保留。
    """
    return None
