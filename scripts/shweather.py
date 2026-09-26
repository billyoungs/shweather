#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""shweather - 上海气象局公开数据接口查询工具
数据源: http://smb.shweather.cn:5678/smb/Home/  (无 Key, GET, JSON)
版本:   v1.3.0

数据源唯一性约束（硬性）:
  1. 只允许访问上海气象局官方接口域名 smb.shweather.cn（ALLOWED_HOSTS 白名单，非白名单直接拒绝）。
  2. 官方接口无响应/返回空/解析失败时，统一输出 {"状态": "无数据", ...}，不启用任何替代数据源。
  3. yesterday 仅覆盖徐家汇/宝山/松江三站（官方"昨天气温实况"仅发布这三站），其余站点直接返回"无数据"。

用法:
  python3 shweather.py <command> [station]

command:
  today      今日实况(最高/最低温、天气、风力、降水概率)
  forecast   未来5日预报
  hourly     逐小时实况(温度/湿度/气压/风/降雨)
  life       今日生活指数(18项)
  life-tmr   明日生活指数
  aqi        空气质量分时段预报
  report     气象报告全文（TxtAction，含官方"昨天气温实况"）
  yesterday  昨日官方气温实况（徐家汇/宝山/松江 最高最低，解析自气象报告）
  alert      气象预警列表
  radar      多普勒雷达图URL列表
  satellite  卫星云图URL列表
  districts  上海10区当日最高/最低气温一览
  stations   列出全部站点ID

station: 站点ID或中文名(如 58362 / 宝山 / 松江), 默认 58367 徐家汇
"""
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.parse as _urlparse

VERSION = "v1.3.0"

# 数据源唯一性：仅允许上海气象局官方域名
ALLOWED_HOSTS = ("smb.shweather.cn",)

# 官方"昨天气温实况"仅发布这三站
YESTERDAY_STATIONS = ("58362", "58367", "58462")

BASE = "http://smb.shweather.cn:5678/smb/Home/"
IMG_BASE = "http://smb.shweather.cn:5678/"

STATIONS = {
    "58361": "闵行", "58362": "宝山", "58365": "嘉定", "58366": "崇明",
    "58367": "徐家汇", "58370": "浦东", "58460": "金山", "58461": "青浦",
    "58462": "松江", "58463": "奉贤",
}
NAME2ID = {v: k for k, v in STATIONS.items()}
NAME2ID["上海"] = "58367"

NO_DATA = {
    "状态": "无数据",
    "数据源": "上海气象局官方接口",
    "说明": "数据仅取自上海气象局官方接口；官方接口未返回可用数据时不启用任何替代数据源",
}


class SourceError(Exception):
    """数据源异常：官方接口不可用、响应异常或非官方来源。"""

    def __init__(self, reason, host=""):
        self.reason = reason
        self.host = host
        super().__init__(f"{reason}（host={host}）" if host else reason)


def resolve_station(s):
    if not s:
        return "58367"
    s = s.strip()
    if s in STATIONS:
        return s
    if s in NAME2ID:
        return NAME2ID[s]
    for name, sid in NAME2ID.items():
        if s in name:
            return sid
    return s  # 兜底: 当作ID直接传


def get(path, **params):
    """通过 curl 请求官方接口。该服务器对 Python urllib 的 HTTP/1.1 请求响应异常缓慢，
    curl 表现稳定，故用子进程调用。任何失败（域名非白名单/请求失败/超时/非JSON）
    统一抛 SourceError，由 need() 转换为标准"无数据"输出。"""
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    host = _urlparse.urlparse(url).netloc.split(":")[0]
    if host not in ALLOWED_HOSTS:
        raise SourceError(f"非官方域名 {host} 已被白名单拒绝", host)
    try:
        r = subprocess.run(
            ["curl", "-s", "--max-time", "20", "-A", "Mozilla/5.0", url],
            capture_output=True, timeout=30,
        )
        if r.returncode != 0:
            raise SourceError(f"curl 请求失败（exit={r.returncode}）", host)
        text = r.stdout.decode("utf-8", errors="replace").strip()
        if not text:
            raise SourceError("官方接口返回空响应", host)
        return json.loads(text)
    except subprocess.TimeoutExpired:
        raise SourceError("官方接口请求超时（30 秒）", host)
    except json.JSONDecodeError as e:
        raise SourceError(f"官方接口响应非 JSON：{e}", host)


def need(fn, *args, **kwargs):
    """统一包装：数据获取/解析失败时输出标准"无数据"JSON，绝不从其他数据源补充。"""
    try:
        return fn(*args, **kwargs)
    except SourceError as e:
        out({"状态": "无数据", "数据源": "上海气象局官方接口",
             "接口": e.host or "未知", "原因": e.reason,
             **{k: v for k, v in NO_DATA.items() if k != "数据源"}})
        return None
    except Exception as e:
        out({"状态": "无数据", "数据源": "上海气象局官方接口",
             "接口": "未知", "原因": f"{type(e).__name__}: {e}",
             **{k: v for k, v in NO_DATA.items() if k != "数据源"}})
        return None


def low_temp(d):
    """兼容 mintepm / mintemp 两种拼写"""
    return d.get("mintemp") or d.get("mintepm") or ""


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def beijing_today():
    """北京时间的今日日期 (YYYY-M-D)"""
    from datetime import datetime, timedelta, timezone
    d = datetime.now(timezone.utc) + timedelta(hours=8)
    return f"{d.year}-{d.month}-{d.day}"


def parse_date(s):
    """从 'YYYY-M-D ...' 形式的字符串提取日期部分"""
    return (s or "").strip().split(" ")[0]


def date_check(datatime):
    """比对数据日期与今天日期，防止返回错误日/陈旧数据。
    返回 None 表示正常，否则返回警告文案。"""
    data_date = parse_date(datatime)
    today = beijing_today()
    if not data_date:
        return f"警告：接口未返回数据时间，无法校验日期（今天为 {today}）"
    if data_date != today:
        return f"警告：数据日期为 {data_date}，与今天 {today} 不符，可能为陈旧/错误日数据，请勿当作今日数据使用"
    return None


def cmd_today(sid):
    d = get("TodayWeather", stationid=sid)
    result = {
        "站点": d.get("citynames") or STATIONS.get(sid.strip(), sid.strip()),
        "最高温": d.get("maxtemp"), "最低温": low_temp(d),
        "白天天气": d.get("weather"), "夜间天气": d.get("weathernight") or d.get("weather2"),
        "风向": d.get("wind"), "风力": d.get("windspeed"),
        "降水概率": d.get("waterprobability"),
        "数据时间": d.get("datatime"), "发布时间": d.get("updatetime"),
    }
    warn = date_check(d.get("datatime"))
    if warn:
        result["日期校验"] = warn
    out(result)


def cmd_forecast(sid):
    data = get("WeatherServiceFiveDay", stationid=sid)
    today = beijing_today()
    rows = []
    for d in data:
        date = parse_date(d.get("foretime"))
        row = {
            "日期": date,
            "最高温": d.get("maxtemp"), "最低温": low_temp(d),
            "白天": d.get("weather"), "夜间": d.get("weathernight"),
            "风": f"{d.get('wind','')} {d.get('windspeed','')}",
            "降水概率": d.get("waterprobability"),
        }
        if date and date < today:
            row["日期校验"] = f"警告：该条日期 {date} 早于今天 {today}，为过期预报"
        rows.append(row)
    if rows and not rows[0]["日期"].startswith(today[:7]):
        rows.insert(0, {"日期校验": f"警告：预报首日 {rows[0]['日期']} 与今天 {today} 差距异常，请核对"})
    out(rows)


def cmd_hourly(sid):
    data = get(f"StationListAction/{sid}")
    out([{
        "时间": d.get("datatime"), "气温": d.get("temperature"),
        "湿度": d.get("humidity"), "气压": d.get("airpress"),
        "风向角度": d.get("winddirection"), "风速": d.get("windlevel"),
        "小时雨量": d.get("rainhour"),
    } for d in data])


def _life(path):
    data = get(path)
    out([{
        "指数": d.get("guidepointname"), "等级": d.get("guidepointlevel"),
        "提示": d.get("leveltips"), "建议": d.get("guidepointtips"),
        "说明": d.get("guidepointdescription"),
    } for d in data])


def cmd_aqi(_sid):
    d = get("GetTextinfoAQI")
    out({"发布时间": d.get("publishtimes"),
         "分时段": [{"时段": t.get("time", "").replace("<br/>", " "),
                     "等级": t.get("aqi"), "AQI范围": t.get("quality"),
                     "首要污染物": (t.get("first") or "").replace("<sub>", "").replace("</sub>", "")}
                    for t in d.get("data", [])]})


def cmd_alert(_sid):
    data = get("GetAlertListByType", type="sh")
    if not data:
        out({"预警": "当前上海市无生效中的气象预警"})
    else:
        out(data)


def _imgs(img_type, top):
    data = get("GetImgInfoList", type=img_type, top=top)
    out([{"时间": d.get("datatime") or d.get("adddatetime"),
          "url": IMG_BASE + d.get("infopath", "")} for d in data])


def cmd_districts(_sid):
    rows = []
    for sid, name in STATIONS.items():
        try:
            d = get("TodayWeather", stationid=sid)
            row = {"站点": name, "stationid": sid,
                   "最高温": d.get("maxtemp"), "最低温": low_temp(d),
                   "天气": d.get("weather"), "数据时间": d.get("datatime")}
            warn = date_check(d.get("datatime"))
            if warn:
                row["日期校验"] = warn
            rows.append(row)
        except Exception as e:
            # 单站失败独立标记"无数据"，不影响其他站
            rows.append({"站点": name, "stationid": sid, "状态": "无数据",
                         "原因": f"{type(e).__name__}: {e}",
                         "说明": "官方接口未返回该站数据，不启用任何替代数据源"})
    out(rows)


def cmd_report(_sid):
    """气象报告全文（含官方"昨天气温实况"：徐家汇/宝山/松江最高最低气温）"""
    d = get("TxtAction")
    out({"发布时间": d.get("updatetime") or d.get("datatime"), "标题": d.get("infotitle"),
         "全文": d.get("infodetail")})


def cmd_yesterday(sid):
    """昨日官方气温实况（从气象报告 TxtAction 的"昨天气温实况"段落解析）。
    官方仅发布徐家汇/宝山/松江三站，其余站点直接返回"无数据"（不发请求）。"""
    sid = sid.strip()
    if sid not in YESTERDAY_STATIONS:
        out({"状态": "无数据", "数据源": "上海气象局官方接口",
             "接口": "TxtAction 气象报告·昨天气温实况",
             "原因": f"官方'昨天气温实况'仅发布徐家汇/宝山/松江三站，{STATIONS.get(sid, sid)} 不在覆盖范围",
             **{k: v for k, v in NO_DATA.items() if k != "数据源"}})
        return
    d = get("TxtAction")
    text = d.get("infodetail", "")
    m = re.search(r"昨天气温实况[：:](.*?)(?:\r?\n\s*\r?\n|预报员)", text, re.S)
    result = {"来源": "TxtAction 气象报告·昨天气温实况",
              "报告发布": d.get("updatetime") or d.get("datatime")}
    if not m:
        out({"状态": "无数据", "数据源": "上海气象局官方接口",
             "接口": "TxtAction 气象报告·昨天气温实况",
             "原因": "报告中未找到昨天气温实况段落",
             **{k: v for k, v in NO_DATA.items() if k != "数据源"}})
        return
    seg = m.group(1)
    for name, hi, lo in re.findall(
            r"([一-龥　 ]+?)最高气温([\d.]+)度[，,]最低气温([\d.]+)度", seg):
        result[name.replace("　", "").replace(" ", "")] = {
            "昨日最高": float(hi), "昨日最低": float(lo)}
    result["原文"] = " ".join(seg.split())
    out(result)


COMMANDS = {
    "today": cmd_today,
    "forecast": cmd_forecast,
    "hourly": cmd_hourly,
    "report": cmd_report,
    "yesterday": cmd_yesterday,
    "life": lambda s: _life("ShzsybDay"),
    "life-tmr": lambda s: _life("ShzsybMorrow"),
    "aqi": cmd_aqi,
    "alert": cmd_alert,
    "radar": lambda s: _imgs("多普勒雷达图", 5),
    "satellite": lambda s: _imgs("卫星云图", 5),
    "districts": cmd_districts,
    "stations": lambda s: out(STATIONS),
}


def main():
    if len(sys.argv) >= 2 and sys.argv[1] in ("--version", "-v"):
        print(VERSION)
        return
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(1)
    cmd = sys.argv[1]
    station = sys.argv[2] if len(sys.argv) > 2 else None
    need(COMMANDS[cmd], resolve_station(station))


if __name__ == "__main__":
    main()
