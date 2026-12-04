# shweather — 上海气象局公开数据查询技能（可移植包）

纯 Python 标准库 + `curl` 封装上海气象局官网使用的公开 JSON 接口，无需任何 API Key 或密钥。

**版本**：v1.4.2（2026-12-04）

## 数据源唯一性约束（硬性）

1. **只允许访问上海气象局官方公开接口** `smb.shweather.cn:5678`。脚本内置 `ALLOWED_HOSTS` 域名白名单，非官方域名请求会被直接拒绝。
2. **采集不到就返回"无数据"**：官方接口无响应、返回空、解析失败时，脚本统一输出 `{"状态": "无数据", ...}`，上层直接照实告知用户，**禁止从任何其他数据源获取或补充**（含搜索引擎、其他天气 API、记忆、推算值）。唯一容错是脚本内部对同一官方接口的有限次重试，不切换来源。
3. **`yesterday` 仅覆盖徐家汇/宝山/松江三站**：官方"昨天气温实况"只发布这三站，其余站点直接返回"无数据"（不发请求）。
4. **`districts` 单站失败独立标记**：个别站点获取失败时输出 `状态: 无数据` 子对象，不影响其他站结果。

## 目录结构

```
shweather/
├── SKILL.md            # 技能说明（触发词、子命令对照、回答规范）
└── scripts/
    └── shweather.py    # 唯一脚本，全部端点封装于此
```

## 环境要求

| 依赖 | 说明 |
|---|---|
| Python 3.7+ | 仅使用标准库（json / re / subprocess / sys / urllib.parse / datetime） |
| curl | 子进程调用。该服务器对 Python urllib 的 HTTP/1.1 请求会挂起，必须走 curl |
| 网络 | 可访问 `http://smb.shweather.cn:5678/`（HTTP 明文非标端口，部分企业网络需放行） |

无第三方包依赖，无需 `pip install`。

## 运行方式

```bash
python3 scripts/shweather.py <command> [station]
```

`station` 支持站点 ID 或中文名（如 `58362` / `宝山` / `松江`），省略默认 `58367` 徐家汇。

| 子命令 | 功能 |
|---|---|
| `today` | 今日实况（最高/最低温、天气、风力、降水概率） |
| `forecast` | 未来 5 日预报 |
| `hourly` | 逐小时实况 |
| `report` | 气象报告全文（含官方"昨天气温实况"） |
| `yesterday` | 昨日官方气温实况（徐家汇/宝山/松江） |
| `life` / `life-tmr` | 今日 / 明日生活指数（18 项） |
| `aqi` | 空气质量分时段预报 |
| `alert` | 气象预警列表 |
| `radar` / `satellite` | 雷达图 / 卫星云图 URL |
| `districts` | 上海 10 区当日最高/最低气温 |
| `stations` | 列出全部站点 ID |

输出统一为 JSON（中文字段名），便于上层 AI 或脚本消费。

## 安装（作为可调用技能）

将解压后的 `shweather/` 目录放入技能目录（默认 `~/.skills/`），然后注册：

```bash
mkdir -p ~/.skills
cp -r shweather ~/.skills/
ima_skill_create -d ~/.skills/shweather/
```

在 ima.copilot 中之后即可用自然语言触发，例如"上海今天多少度"、"shweather 查询昨天最高几度"。

也可脱离技能系统单独使用——直接跑脚本即可，路径无关：

```bash
python3 /任意路径/shweather/scripts/shweather.py today 宝山
```

## 数据接口

- 主接口：`http://smb.shweather.cn:5678/smb/Home/`（GET，无 Key，标准 JSON）
- 图片前缀：`http://smb.shweather.cn:5678/`
- 覆盖范围：上海 10 个国家站（闵行 58361、宝山 58362、嘉定 58365、崇明 58366、徐家汇 58367、浦东 58370、金山 58460、青浦 58461、松江 58462、奉贤 58463）

## 已知坑（脚本内已处理，移植时勿改回）

1. **必须用 curl**：urllib 请求该服务器会超时挂起。
2. **最低温字段拼写不一**：徐家汇站为 `mintepm`，分区站为 `mintemp`，脚本已兼容两者。
3. **日期校验**：`today`/`forecast`/`districts` 会自动附加 `日期校验` 字段，出现即表示数据不属于当日（分区站曾返回陈旧历史数据），不得当作今日气温陈述。
4. **昨日气温必须走 `yesterday`**：官方"昨天气温实况"发布在气象报告接口 `TxtAction` 的正文里，逐小时实况推算会偏差（实测 29.8℃ vs 官方 30.4℃）。该口径仅覆盖徐家汇/宝山/松江三站，其余站返回"无数据"。
5. **报告中站名含全角空格**（"宝　山"、"松　江"），正则匹配需包含 U+3000。
6. **`TxtAction` 无 `createtime`**，发布时间取 `updatetime`。

## 变更历史

- v1.4.2：修复 AgentScope.io 上传校验——`plugin.json` 补充必填 `entry.backend` 字段（后端入口 `plugin_entry.py`，Skill 型插件占位入口），满足平台 entry 校验。
- v1.4.1：修复 AgentScope.io 上传校验——`plugin.json` 补充必填 `id` 字段（kebab-case 唯一标识，取值 `shweather`），满足平台 manifest 校验。
- v1.4.0：新增 AgentScope.io / Agent Plugins 平台兼容——根目录新增 `plugin.json`（Agent Plugins 1.0.0 manifest），并新增 `skills/shweather/` 兼容目录（`SKILL.md` + `scripts/`），实现跨平台可移植分发；原技能结构保留不变。
- v1.3.0：数据源约束全面收紧——`ALLOWED_HOSTS` 白名单在 `get()` 层强制校验（非官方域名直接拒绝）；新增 `SourceError` + `need()` 统一包装，所有命令失败时输出标准 `{"状态": "无数据", ...}`；`yesterday` 非徐家汇/宝山/松江三站直接返回"无数据"（不发请求）；`districts` 单站失败独立标记为"无数据"；新增 `--version` 输出。
- v1.2.0：新增数据源唯一性约束（ALLOWED_HOSTS 域名白名单 + SourceError + need() 统一无数据输出）；全部命令走 need() 包装；districts 单站失败不影响其他站；yesterday 非三站直接返回"无数据"。
- v1.1.0：新增 yesterday（TxtAction 官方口径）、日期校验、report 子命令。
- v1.0.0：初版，覆盖 10 个子命令。

## 许可

**禁止商用。** 本脚本为上海气象局公开数据接口的调用封装，仅供个人学习与科研使用，不得用于任何商业用途或商业产品。接口数据版权归上海市气象局所有；使用本脚本即表示同意遵守官方数据使用规定。允许在保留本声明的前提下自由使用、修改与分发（非商业场景）。
