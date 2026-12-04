# -*- coding: utf-8 -*-
"""
bid_radar —— 招标信息捕捉（skill: bid-catcher）
35 家可抓平台并行采集 + 关键词精准筛选 + 日报输出

用法：
  python bid_radar.py                          # 抓今天全量，出日报
  python bid_radar.py --date 2026-12-05        # 指定日期
  python bid_radar.py --preset 培训            # 用预设关键词
  python bid_radar.py --kw 培训,课程,讲师       # 自定义关键词
  python bid_radar.py --sites 6,9,24           # 只抓指定站点
  python bid_radar.py --list                   # 查看站点清单与状态
  python bid_radar.py --static-only            # 只跑静态站（更快，不启浏览器）
"""
import argparse, json, os, re, ssl, subprocess, sys, tempfile, time
import urllib.request, urllib.error
from urllib.parse import urljoin
import concurrent.futures as cf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules as R

# ============================================================
# 一、站点配置
#   mode: static = HTTP 直取（快）; render = Playwright 真实浏览器（慢但能拿 JS 渲染内容）
# ============================================================
SITES = [
 dict(id=2,  name="中国铁塔电子采购平台", mode="static", url="https://ebid.chinatowercom.cn/", cat="央企"),
 dict(id=9,  name="中国邮政电子采购平台", mode="static", url="https://cg.11185.cn/", cat="央企"),
 dict(id=10, name="中信金控采购共享平台", mode="render", url="https://ebid.cfhc.citic/cms/default/webfile/ywgg1/index.html", cat="金融"),
 dict(id=18, name="安徽省招标投标信息网", mode="static", url="https://www.ahtba.org.cn/site/home/index", cat="地方政府"),
 dict(id=20, name="金采网", mode="render", url="http://www.cfcpn.com/jcw/index", cat="金融"),
 dict(id=23, name="南方电网供应链平台", mode="static", url="https://www.bidding.csg.cn/zbcg/index.jhtml", cat="央企"),
 dict(id=24, name="中国人民保险人保e采", mode="static", url="https://ec.picc.com/cms/default/webfile/index.html", cat="金融"),
 dict(id=33, name="华润守正采购交易平台", mode="static", url="https://www.szecp.com.cn/index.html", cat="央企"),
 dict(id=34, name="邮储银行邮银易采", mode="render", url="https://cg.psbc.com/cms/default/webfile/1ywgg1/index.html", cat="金融"),
 dict(id=36, name="中国南方航空采购招标网", mode="render", url="https://csbidding.csair.cn/", cat="航空"),
 dict(id=42, name="国铁采购平台", mode="render", url="https://cg.95306.cn/", cat="央企"),
 dict(id=44, name="新疆阳光采购平台", mode="static", url="https://www.xjygcg.com/", cat="地方政府"),
 dict(id=46, name="航空工业电子招投标平台", mode="static", url="https://ebid.eavic.com/cms/index.htm", cat="军工"),
 dict(id=5,  name="中国招投标网", mode="render", url="http://www.infobidding.com/", cat="第三方"),

 dict(id=3,  name="东航集团集采平台", mode="render", url="https://caigou.ceair.com/portal/index", cat="航空"),
 dict(id=4,  name="国家电网电子商务平台", mode="render", url="https://ecp.sgcc.com.cn/ecp2.0/portal/#/", cat="央企"),
 dict(id=6,  name="建设银行龙集采", mode="render", url="https://ibuy.ccb.com/#/", cat="金融"),
 dict(id=8,  name="招商银行采购管理平台", mode="render", url="https://xcg-nginx.paas.cmbchina.com/portal/page/platEnter.html", cat="金融"),
 dict(id=11, name="中国移动采购招标网", mode="render", url="https://b2b.10086.cn/#/biddingHall", cat="运营商"),
 dict(id=12, name="中国电信阳光采购网", mode="render", url="https://caigou.chinatelecom.com.cn/search", cat="运营商"),
 dict(id=16, name="中国银行中银智采", mode="render", url="https://ctpch.fmscop.bankofchina.com/pcm/#/first-page", cat="金融"),
 dict(id=17, name="深圳能源电子招标平台", mode="render", url="https://zb.sec.com.cn/", cat="能源"),
 dict(id=19, name="中车产业链供应链平台", mode="render", url="https://www.crrcgo.cc/#/homePage", cat="央企"),
 dict(id=21, name="农业银行农银e采", mode="render", url="https://jc.abchina.com.cn/puc/#/homeLogin", cat="金融"),
 dict(id=22, name="中船集团采购平台", mode="render", url="https://www.ebuycsemc.com/#/portalsitehome", cat="军工"),
 dict(id=26, name="浙江政府采购网", mode="render", url="https://zfcg.czt.zj.gov.cn/site/home", cat="地方政府"),
 dict(id=28, name="银联商务供应商平台", mode="render", url="https://supplier.chinaums.com/", cat="金融"),
 dict(id=29, name="工商银行工银集采", mode="render", url="https://jc.icbc.com.cn/#/main", cat="金融"),
 dict(id=31, name="广发银行供应商平台", mode="render", url="https://gfcg.cgbchina.com.cn/", cat="金融"),
 dict(id=32, name="浙商银行数智采购平台", mode="render", url="https://ccgp.szcgpt.czbank.com/", cat="金融"),
 dict(id=37, name="广西投资集团电子采购", mode="render", url="https://www.gigeps.com", cat="地方国企"),
 dict(id=40, name="深圳公共资源交易中心", mode="render", url="https://www.szexgrp.com", cat="地方政府"),
 dict(id=43, name="西部矿业阳光电商", mode="render", url="https://ec.westmining.com", cat="地方国企"),
 dict(id=47, name="中化电子招投标", mode="render", url="https://ebid.sinochemitc.com/web-portal/#/home", cat="央企"),
 dict(id=48, name="中国石油招标投标网", mode="render", url="https://www.cnpcbidding.com/", cat="央企"),
]

# 省级政府采购平台：首页静态即公告列表的 6 省（实测 2026-12-04，零适配）
PROV_SITES = [
 dict(id=51, name="湖北省政府采购网", mode="static", url="http://www.ccgp-hubei.gov.cn/", cat="省级政采"),
 dict(id=52, name="天津市政府采购网", mode="static", url="http://www.ccgp-tianjin.gov.cn/", cat="省级政采"),
 dict(id=53, name="西藏自治区政府采购网", mode="static", url="http://www.ccgp-xizang.gov.cn/", cat="省级政采"),
 dict(id=54, name="河南省政府采购网", mode="static", url="https://zfcg.henan.gov.cn/", cat="省级政采"),
 dict(id=55, name="江苏省政府采购网", mode="static", url="http://www.ccgp-jiangsu.gov.cn/", cat="省级政采"),
 dict(id=56, name="云南省政府采购网", mode="static", url="http://www.ccgp-yunnan.gov.cn/", cat="省级政采"),
]

# 政采云系：纯 JSON 接口，无需浏览器。cats 存的是「分类 ID」，运行时拼 f"{site_id}-{id}"
# cats 的 value 也可以直接写字符串码（如山西的 "ZcyAnnouncement2"），整串当 categoryCode。
# proto：浙江/安徽是 https；上海/湖南/山西实测必须 http，走 https 会 SSL 断连。
# 实测日产量（2026-12-04）：上海 630 条、湖南 454 条 —— 比 ccgp 全省上报量高一个数量级。
ZCY_SITES = [
 dict(id=57, name="浙江政府采购网", mode="zcy", host="zfcg.czt.zj.gov.cn",
      site_id=110, cat="省级政采",
      cats={"采购意向": 600268, "招标公告": 684034, "非招标公告": 511933,
            "更正公告": 912804, "资格预审公告": 306476}),
 dict(id=58, name="上海政府采购网", mode="zcy", host="www.zfcg.sh.gov.cn", proto="http",
      site_id=77, cat="省级政采", cats={"政府采购项目公告": 938917}),
 dict(id=59, name="湖南政府采购网", mode="zcy", host="www.ccgp-hunan.gov.cn", proto="http",
      site_id=160, cat="省级政采", cats={"项目信息": 396330}),
 dict(id=60, name="山西政府采购网", mode="zcy", host="www.ccgp-shanxi.gov.cn", proto="http",
      site_id=7, cat="省级政采", page_size=50, gap=3.0,
      cats={"项目公告": "ZcyAnnouncement2"}),
]

# 同一套接口，但纯 HTTP 会返回 JS 挑战页，必须在浏览器内 fetch。
# 实测日产量（2026-12-04）：吉林 80 条、新疆 28 条、青海 1 条（青海本身发布量极小）。
ZCY_BROWSER_SITES = [
 dict(id=61, name="吉林政府采购网", mode="zcy", host="www.ccgp-jilin.gov.cn", proto="http",
      site_id=104, cat="省级政采", cats={"项目公告": "ZcyAnnouncement2"}),
 dict(id=62, name="新疆政府采购网", mode="zcy", host="www.ccgp-xinjiang.gov.cn", proto="http",
      site_id=65, cat="省级政采",
      cats={"项目公告": "ZcyAnnouncement2", "采购意向": "ZcyAnnouncement1"}),
 dict(id=63, name="青海政府采购网", mode="zcy", host="www.ccgp-qinghai.gov.cn", proto="http",
      site_id=63, cat="省级政采", cats={"项目公告": "ZcyAnnouncement3001"}),
]

# 政采云但加了指纹校验（captcha.ticket.error），浏览器内 fetch 仍被拦：
# 安徽 www.ccgp-anhui.gov.cn、广西 www.ccgp-guangxi.gov.cn
# 需先拿到 captcha ticket（调 /portal/captcha 之类接口换 token），暂列待攻。

# 已确认抓不到的 14 家：默认跳过，不浪费时间和 IP
BLOCKED = {
 1:  "风控拦截：列表接口触发阿里云盾 URL 阻断，需官方「信息API服务」付费通道",
 7:  "连不上：one.cnncecp.com 返回 0 字节，服务端拒绝无响应",
 13: "WAF 412：nginx 层直接拒绝，需 JS 动态令牌",
 14: "WAF 403 且为第三方站，华能官方入口应为 ec.chng.com.cn",
 15: "WAF 412：与联通同款拦截机制",
 25: "需供应商账号登录：49 家中唯一真需账号的站",
 27: "WAF：返回「请求已被阻断 EventID」，安全防护页",
 30: "WAF：交通银行网安防护系统直接阻断",
 35: "WAF：访问行为未经授权已被拦截",
 38: "数据源错误：第三方聚合站，非中石油官方（第 48 项才是）",
 39: "WAF：公告列表页返回「疑似攻击行为，事件ID」",
 41: "非采购平台：集团官网，采购信息在第 9 项 cg.11185.cn",
 45: "WAF 403 + 原表网址用全角冒号需修正",
 49: "风控不稳定：抓到过 9 条后连续 RemoteDisconnected",
}

# ============================================================
# 二、关键词
# ============================================================
PRESETS = {
 "培训": ["培训","课程","讲师","师资","研修","教学","训练营","研学","党课","党校",
          "继续教育","职业资格","考试服务","命题","课件","学习平台","在线学习","企业大学",
          "商学院","学堂","内训","外训","集训","轮训","拓展训练","管理培训","技能培训",
          "职业培训","岗位培训","干教","党性教育","人才发展","培训中心","教育学院"],
 "咨询": ["咨询","顾问","诊断","方案设计","可行性研究","评估","审计","调研"],
 "IT":   ["软件","系统","平台","信息化","数字化","云服务","运维","开发","数据治理","人工智能"],
}
# 采购类要求：标题必须像一条采购公告，不是行业新闻
BID_REQ = re.compile(r"(采购|招标|磋商|询价|比选|遴选|谈判|成交|中标|征集|发包|邀标|公告|公示)")
NOISE   = re.compile(r"(成功举办|圆满|开班仪式|举行|召开|落幕|关于举办|大会|论坛|协会|"
                      r"研讨会在|会议|聚焦|指引培训|莅临|调研|走访)")
DEF_NEG = ["设备","工程","加固","改造","家具","食材","物业","印刷","图书采购","用纸",
           "教学楼","教学设备","实训室建设","发电机","租赁"]

# ============================================================
# 三、抓取
# ============================================================
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

def _ctx():
    c = ssl.create_default_context()
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE
    c.options |= 0x40000
    return c

def fetch_static(url, timeout=25):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9"})
    r = urllib.request.urlopen(req, timeout=timeout, context=_ctx())
    b = r.read(2500000)
    h = b.decode("utf-8", "ignore")
    if h.count("\ufffd") > 60:
        h = b.decode("gbk", "ignore")
    return h

# ============================================================
# 四、解析（三路兼容：表格行 / 列表项 / 纯文本行）
# ============================================================
DATE_PAT = re.compile(r"(20\d{2})\s*[-/\.年]\s*(\d{1,2})\s*[-/\.月]\s*(\d{1,2})")
# 只有月日、无年份（安徽/华润等站常见「12-04」）
DATE_MD_PAT = re.compile(r"(?<!\d)(\d{1,2})\s*[-/月]\s*(\d{1,2})(?!\d)")
# 投标场景的关键字段：截止/开标时间比发布日期更值钱
DEADLINE_LABEL = re.compile(r"(截止时间|报名截止|投标截止|报价截止|递交截止|响应文件(递交)?截止|"
                            r"开标时间|竞标截止|获取.*文件.*截止)")
# 「采购单位：XXX」「联系方式：」这类不是标题
META_LINE = re.compile(r"^(采购单位|招标单位|采购人|招标人|发布时间|发布日期|截止时间|开标时间|"
                       r"联系人|联系电话|联系方式|地址|代理机构|预算金额|项目编号|所属地区)[:：]")
NAV_NOISE = re.compile(r"^(更多|查看|详情|下一页|上一页|首页|尾页|查看更多|帮助中心|操作指引|"
                       r"法律法规|关于我们|网站地图|联系我们|用户登录|免费注册|注册|登录)$")

def _clean(s):
    return re.sub(r"[\s\u00a0\u3000]+", " ", s or "").strip(" -|·>→\t")

def _d(m):
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

def parse_rows(html, base):
    out = []
    for tr in re.findall(r"<tr\b.*?</tr>", html, re.S | re.I):
        cells = [_clean(re.sub(r"<[^>]+>", " ", c))
                 for c in re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S | re.I)]
        cells = [c for c in cells if c]
        if not cells:
            continue
        rowtext = " ".join(cells)
        m = DATE_PAT.search(rowtext)
        date = _d(m) if m else ""
        cand = [c for c in cells if 10 <= len(c) <= 180 and BID_REQ.search(c) and not NAV_NOISE.match(c)]
        if not cand:
            continue
        title = _clean(DATE_PAT.sub("", max(cand, key=len)))
        if len(title) < 10:
            continue
        hm = re.search(r'href=["\']([^"\']+)["\']', tr)
        url = ""
        if hm:
            u = hm.group(1)
            if u.startswith("//"):
                url = "https:" + u
            elif u.startswith("/"):
                p = base.split("/")
                url = p[0] + "//" + p[2] + u
            elif u.startswith("http"):
                url = u
        out.append(dict(title=title[:200], date=date, url=url))
    return out

def _md(m, base_year=None):
    """补全只有月日的日期。跨年时减一年。"""
    y = base_year or int(time.strftime("%Y"))
    try:
        d = f"{y}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        if d > time.strftime("%Y-%m-%d"):
            d = f"{y - 1}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        return d
    except Exception:
        return ""


def find_date_near(lines, i, rad=10):
    """
    在条目附近找日期，区分「发布日期」与「投标截止时间」。
    实测：人保e采、东航等站只给「截止时间」不给发布时间，而这个字段对投标更有用。

    搜索顺序很关键：本行 → 向后 → 向前。人保的结构是
      标题(第1行) … 采购单位(第7行) / 截止时间：(第9行) / 2026-12-10(第10行)
    若先向前找，会命中上一条的日期，整站日期全部串位。
    """
    date, dl = "", ""
    n = len(lines)
    order = [i] + list(range(i + 1, min(n, i + rad + 1))) + list(range(i - 1, max(-1, i - rad - 1), -1))
    for j in order:
        txt = lines[j]
        clean = _clean(txt)
        if not clean or len(clean) > 30:
            continue
        m = DATE_PAT.search(txt)
        d = _d(m) if m else ""
        if not d and len(clean) <= 14:
            m2 = DATE_MD_PAT.search(txt)
            d = _md(m2) if m2 else ""
        if not d:
            continue
        ctx = clean + " " + (_clean(lines[j - 1]) if j > 0 else "")
        if DEADLINE_LABEL.search(ctx):
            dl = dl or d
        else:
            date = date or d
        if date and dl:
            break
    return date, dl


def html_to_lines(html):
    """
    HTML → 文本行。静态站大量用 <li>/<div> 列表，标题在 <a> 内、日期在同级 <span>，
    parse_rows 只认 <tr> 表格、parse_links 只看 <a> 内部，这类站就全丢日期。
    """
    h = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    h = re.sub(r"</(div|li|tr|p|dd|dt|h[1-6]|section|article|td|th)>", "\n", h, flags=re.I)
    h = re.sub(r"<br\s*/?>", "\n", h, flags=re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    h = (h.replace("&nbsp;", " ").replace("&amp;", "&")
          .replace("&lt;", "<").replace("&gt;", ">").replace("&#39;", "'"))
    return [_clean(x) for x in h.split("\n")]


def html_anchors(html):
    return [(_clean(re.sub(r"<[^>]+>", " ", inner)), href)
            for href, inner in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
                                          html, re.S | re.I)]


def parse_lines(lines, anchors):
    out = []
    n = len(lines)
    for i, ln in enumerate(lines):
        t = _clean(ln)
        if not (10 <= len(t) <= 200) or not BID_REQ.search(t) or NAV_NOISE.match(t):
            continue
        if META_LINE.match(t):
            continue
        if re.fullmatch(r"[\d\s\-/\.年月日:]+", t):
            continue
        date, dl = find_date_near(lines, i)
        title = _clean(DATE_PAT.sub("", t))
        if len(title) < 10:
            continue
        url = ""
        for at, ah in anchors:
            if at and (at in t or t in at) and len(at) > 8:
                url = ah
                break
        out.append(dict(title=title[:200], date=date, dl=dl, url=url))
    return out

def parse_links(html, base):
    out = []
    for href, inner in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
        t = _clean(re.sub(r"<[^>]+>", " ", inner))
        if not (10 <= len(t) <= 200) or not BID_REQ.search(t) or NAV_NOISE.match(t):
            continue
        if "javascript" in href:
            continue
        m = DATE_PAT.search(t)
        title = _clean(DATE_PAT.sub("", t))
        if len(title) < 10:
            continue
        u = href
        if u.startswith("//"):
            u = "https:" + u
        elif u.startswith("/"):
            p = base.split("/")
            u = p[0] + "//" + p[2] + u
        elif not u.startswith("http"):
            continue
        out.append(dict(title=title[:200], date=_d(m) if m else "", url=u))
    return out

def merge(items):
    """
    三路解析结果按标题去重。
    注意不能「先到先得」——parse_rows/parse_links 常常拿到标题却丢了日期，
    日期只有 parse_lines 才有。按字段合并，谁有信息用谁的。

    还有一个坑：同一站在不同解析路径下会给出完整版和截断版标题
    （河南实测「洛阳市预算绩效评价中心2024年…」和「洛阳市预算绩效评…」同条出现）。
    精确 key 匹配不上，所以按前 8 字分桶后做前缀包含判定。
    """
    best, order = {}, []
    entries, buckets = [], {}   # entries: [(key, item)]；buckets: 前 8 字 → [下标]
    for it in items:
        k = re.sub(r"[\s\W]", "", it["title"])[:26]
        if len(k) < 8:
            continue
        head = k[:8]
        idx = None
        for i in buckets.get(head, ()):
            ek = entries[i][0]
            if k.startswith(ek) or ek.startswith(k):
                idx = i
                break
        if idx is None:
            entries.append((k, it))
            buckets.setdefault(head, []).append(len(entries) - 1)
            continue
        ek, eit = entries[idx]
        if len(k) > len(ek):                 # 新标题更完整：换 key，字段互补
            merged = dict(it)
            for f in ("date", "dl", "url"):
                if not merged.get(f) and eit.get(f):
                    merged[f] = eit[f]
            entries[idx] = (k, merged)
        else:                                # 老标题更长，只补字段
            for f in ("date", "dl", "url"):
                if not eit.get(f) and it.get(f):
                    eit[f] = it[f]
    res = [it for _, it in entries]
    res.sort(key=lambda x: ((x.get("date") or x.get("dl") or "0000-00-00")), reverse=True)
    return res

# ============================================================
# 五、Playwright 渲染抓取
# ============================================================
JS_ANCHORS = "()=>Array.from(document.querySelectorAll('a')).map(a=>[(a.innerText||'').trim(),a.href||''])"
MENU_WORDS = ["招标公告","采购公告","公告公示","招标信息","采购信息","交易信息","招标采购公告",
              "公告信息","信息公告","交易公告","招标投标","采购公示"]

def extract_page(page):
    page.wait_for_timeout(1200)
    html = page.content()
    try:
        lines = page.inner_text("body").split("\n")
    except Exception:
        lines = []
    try:
        anchors = page.evaluate(JS_ANCHORS)
    except Exception:
        anchors = []
    return merge(parse_rows(html, page.url) + parse_lines(lines, anchors) + parse_links(html, page.url))

def drill(page, date, max_try=10):
    """首页没有当日数据就点二级菜单下钻"""
    best = []
    tries = 0
    for w in MENU_WORDS:
        try:
            loc = page.get_by_text(w, exact=True)
            cnt = loc.count()
        except Exception:
            continue
        for i in range(min(cnt, 2)):
            if tries >= max_try:
                return best
            tries += 1
            try:
                el = loc.nth(i)
                if not el.is_visible():
                    continue
                el.click(timeout=4000)
                page.wait_for_timeout(5500)
                got = extract_page(page)
                if len([x for x in got if x["date"] == date]) > len([x for x in best if x["date"] == date]):
                    best = got
                if len([x for x in best if x["date"] == date]) >= 5:
                    return best
            except Exception:
                continue
    return best

def _scroll_deep(page, max_scroll=8, step=2600):
    """
    向下滚动累积加载，直到正文长度不再增长（到底）或达到 max_scroll。
    单次滚动只能拿到首屏，跑「一周」窗口会严重漏标——央企采购平台一天几十条，
    首屏只覆盖最近 2-3 天。这里用正文长度做探针，比每次整页解析便宜。
    """
    prev = -1
    for _ in range(max_scroll):
        try:
            cur = page.evaluate("() => document.body ? document.body.innerText.length : 0")
        except Exception:
            break
        if cur <= prev:
            break
        prev = cur
        try:
            page.mouse.wheel(0, step)
            page.wait_for_timeout(1500)
        except Exception:
            break


def crawl_render(sites, date, headless=True, max_scroll=8):
    from playwright.sync_api import sync_playwright
    res = []
    with sync_playwright() as pw:
        for s in sites:
            t0 = time.time()
            browser = pw.chromium.launch(channel="chrome", headless=headless,
                                         args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(viewport={"width": 1680, "height": 2600},
                                      locale="zh-CN", user_agent=UA)
            page = ctx.new_page()
            page.set_default_timeout(26000)
            items, note = [], ""
            try:
                page.goto(s["url"], wait_until="domcontentloaded", timeout=65000)
                page.wait_for_timeout(6000)
                _scroll_deep(page, max_scroll=max_scroll)
                items = extract_page(page)
                note = "首页+滚屏"
                if len([x for x in items if x["date"] == date]) < 3:
                    d = drill(page, date)
                    if len([x for x in d if x["date"] == date]) > len([x for x in items if x["date"] == date]):
                        items, note = d, "下钻"
            except Exception as e:
                note = "ERR:" + type(e).__name__
            finally:
                try:
                    browser.close()
                except Exception:
                    pass
            res.append(dict(site=s, items=items, note=note, sec=round(time.time() - t0, 1)))
            print(f'  [{s["id"]:>2}] {s["name"][:20]:<22} {len(items):>4} 条  {note}  {round(time.time()-t0,1)}s', flush=True)
    return res

def crawl_static(sites):
    def one(s):
        try:
            html = fetch_static(s["url"])
            items = merge(parse_rows(html, s["url"]) + parse_links(html, s["url"])
                          + parse_lines(html_to_lines(html), html_anchors(html)))
        except Exception:
            items = []
        # 出口统一规范化：三路解析各有各的毛病，在这里收口
        #   1) 标题带代理机构后缀/[平台前缀]/截断拼接 → clean_title
        #   2) 相对 URL 补全（河南实测会吐出 /henan/content?infoId=…）
        for it in items:
            it["title"] = clean_title(it.get("title") or "")
            u = (it.get("url") or "").strip()
            if u and not u.startswith("http"):
                if u.startswith("//"):
                    u = "https:" + u
                elif u.startswith("/"):
                    u = urljoin(s["url"], u)
            it["url"] = u
        return dict(site=s, items=merge(items), note="static", sec=0)
    out = []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(one, sites):
            out.append(r)
            print(f'  [{r["site"]["id"]:>2}] {r["site"]["name"][:20]:<22} {len(r["items"]):>4} 条  static', flush=True)
    return out


# ============================================================
# 四之二、政采云系省级平台（纯 JSON 接口，无浏览器、无验证）
#
# 实测浙江：POST /portal/category 即可，pageSize 最大 100。
# 返回字段比列表页更全——publishDate 精确到分钟、bidOpeningTime（开标时间）、
# purchaseName（采购人）、projectCode、gpCatalogName（品目）直接给，无需抓详情页。
# ============================================================
def _zcy_post(host, payload, timeout=25, proto="https"):
    import urllib.request
    body = json.dumps(payload).encode()
    hd = {"User-Agent": UA, "Content-Type": "application/json;charset=UTF-8",
          "Accept": "application/json, text/plain, */*",
          "Origin": f"{proto}://{host}", "Referer": f"{proto}://{host}/"}
    req = urllib.request.Request(f"{proto}://{host}/portal/category", data=body,
                                 headers=hd, method="POST")
    with urllib.request.urlopen(req, timeout=timeout, context=_ctx()) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def _ts2date(ts):
    """毫秒时间戳 → YYYY-MM-DD；失败返回空串。"""
    try:
        from datetime import datetime as _dt
        return _dt.fromtimestamp(int(ts) / 1000).strftime("%Y-%m-%d")
    except Exception:
        return ""


def crawl_zcy(sites, since, until, max_pages=12):
    """政采云系：按分类翻页，只取 [since, until] 窗口内。

    cats 的 value 支持两种写法：
      · int   → 拼成 "{site_id}-{值}"（如浙江 110-684034）
      · str   → 整串直接当 categoryCode（如山西 "ZcyAnnouncement2"）
    各省 proto 不同：浙江/安徽是 https，上海/湖南/山西是 http。
    """
    from urllib.parse import quote

    def one(s):
        items, err = [], ""
        proto = s.get("proto", "https")
        # 个别省（山西）有严格频率限制：连发几次就 429，与 pageSize 无关。
        # 用 site 级 gap 限速，page_size 也可按站调小。
        ps = s.get("page_size", 100)
        gap = s.get("gap", 0)
        for cname, cid in s["cats"].items():
            code = cid if isinstance(cid, str) else f'{s["site_id"]}-{cid}'
            for pn in range(1, max_pages + 1):
                try:
                    d = _zcy_post(s["host"], {
                        "pageNo": pn, "pageSize": ps, "categoryCode": code,
                        "isGov": True, "_t": 0,
                        "publishDateBegin": since, "publishDateEnd": until},
                        proto=proto)
                    dd = d["result"]["data"]
                    arr = dd.get("data") or []
                except Exception as e:
                    err = type(e).__name__
                    break
                if gap:
                    import time as _t
                    _t.sleep(gap)
                for x in arr:
                    dt = _ts2date(x.get("publishDate"))
                    if not dt or dt < since:
                        continue
                    aid = x.get("articleId") or ""
                    items.append(dict(
                        title=clean_title(x.get("title") or ""),
                        rawtitle=_clean(x.get("title") or "")[:200],
                        date=dt, ts=_ts2date(x.get("bidOpeningTime")) or "",
                        dl=_ts2date(x.get("bidOpeningTime")),
                        url=f'https://{s["host"]}/luban/detail?parentId=600007&articleId={quote(aid)}' if aid else "",
                        btype=cname, region=_clean(x.get("districtName") or ""),
                        buyer=_clean(x.get("purchaseName") or ""),
                        proj=_clean(x.get("projectName") or "")))
                if len(items) and len(arr) < ps:
                    break
                if not arr:
                    break
        return dict(site=s, items=merge(items), note=("zcy" + (f":{err}" if err else "")), sec=0)

    out = []
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for r in ex.map(one, sites):
            out.append(r)
            nd = len([x for x in r["items"] if since <= (x["date"] or "") <= until])
            print(f'  [{r["site"]["id"]:>2}] {r["site"]["name"][:20]:<22} {nd:>4} 条  {r["note"]}', flush=True)
    return out


def crawl_zcy_browser(sites, since, until, max_pages=8, page_size=50):
    """政采云「需过 JS 反爬挑战」的省：在已渲染页面内 fetch，复用挑战后的 cookie。

    实测 2026-12-04：吉林 / 新疆 / 青海的 /portal/category 纯 HTTP 返回
    <textarea id="renderData"> 的 JS 挑战页（阿里云滑块前置），拿不到 JSON。
    但在已渲染的页面里 fetch 同域接口就正常——不必解验证码。
    代价：每省起一次浏览器 + 等首页渲染，约 8-12 秒。
    """
    from urllib.parse import quote
    from playwright.sync_api import sync_playwright

    JS = """
    async ([code, pn, size, since, until]) => {
      try {
        const r = await fetch('/portal/category', {
          method: 'POST',
          headers: {'Content-Type': 'application/json;charset=UTF-8',
                    'Accept': 'application/json, text/plain, */*'},
          body: JSON.stringify({pageNo: pn, pageSize: size, categoryCode: code,
                                isGov: true, _t: 0,
                                publishDateBegin: since, publishDateEnd: until})
        });
        const t = await r.text();
        let d;
        try { d = JSON.parse(t); } catch (e) { return {err: 'nonjson'}; }
        const dd = (d.result && d.result.data) || {};
        const arr = dd.data || [];
        return {total: dd.total, items: arr.map(x => ({
          title: x.title || '', aid: x.articleId || '',
          pub: x.publishDate || 0, open: x.bidOpeningTime || 0,
          dist: x.districtName || '', buyer: x.purchaseName || ''}))};
      } catch (e) { return {err: String(e).slice(0, 60)}; }
    }
    """
    out = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True,
                                     args=["--no-sandbox", "--disable-dev-shm-usage"])
        for s in sites:
            items, err, used = [], "", 0
            ctx = None
            try:
                ctx = browser.new_context(viewport={"width": 1400, "height": 1000},
                                          locale="zh-CN", user_agent=UA)
                page = ctx.new_page()
                page.set_default_timeout(40000)
                proto = s.get("proto", "http")
                page.goto(f'{proto}://{s["host"]}/', wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(5000)
                for cname, cid in s["cats"].items():
                    code = cid if isinstance(cid, str) else f'{s["site_id"]}-{cid}'
                    for pn in range(1, max_pages + 1):
                        r = page.evaluate(JS, [code, pn, page_size, since, until])
                        if r.get("err"):
                            err = r["err"]
                            break
                        arr = r.get("items") or []
                        used += 1
                        for x in arr:
                            dt = _ts2date(x.get("pub"))
                            if not dt or dt < since:
                                continue
                            items.append(dict(
                                title=clean_title(x.get("title") or ""),
                                rawtitle=_clean(x.get("title") or "")[:200],
                                date=dt, ts=_ts2date(x.get("open")) or "",
                                dl=_ts2date(x.get("open")),
                                url=(f'https://{s["host"]}/luban/detail?parentId=600007&articleId={quote(x["aid"])}'
                                     if x.get("aid") else ""),
                                btype=cname, region=_clean(x.get("dist") or ""),
                                buyer=_clean(x.get("buyer") or ""), proj=""))
                        if len(arr) < page_size:
                            break
                        page.wait_for_timeout(500)
            except Exception as e:
                err = type(e).__name__
            finally:
                try:
                    ctx and ctx.close()
                except Exception:
                    pass
            out.append(dict(site=s, items=merge(items),
                            note=f"zcy-js:{used}页" + (f":{err}" if err else ""), sec=0))
            print(f'  [{s["id"]:>2}] {s["name"][:20]:<22} {len(items):>4} 条  {out[-1]["note"]}', flush=True)
        try:
            browser.close()
        except Exception:
            pass
    return out


# ============================================================
# 五之二、中国政府采购网（ccgp.gov.cn）——不需要人机验证的全国源
#
# ctbpsp.com 的价值在于「全国聚合」，但它每次要过 VAPTCHA 轨迹验证，无人值守做不到。
# 而 ccgp 的地方公告列表是【原始发布源】，且：
#   · 无验证，纯静态 GET
#   · 列表每条自带 发布时间 / 地域 / 采购人 —— 正好是投标决策需要的字段
#   · ctbpsp 抓的就是这批公告，走原始源等于跳过中间商
# 代价：列表只保留最近约 20 页（实测 index_20 已退到 28 分钟前），
#      所以必须高频轮询，跑一次覆盖不了全天。
# ============================================================
CCGP_SITES = [
    dict(id=101, name="中国政府采购网·地方公告", url="http://www.ccgp.gov.cn/cggg/dfgg/",
         mode="ccgp", cat="政府采购-地方"),
    dict(id=102, name="中国政府采购网·中央公告", url="http://www.ccgp.gov.cn/cggg/zygg/",
         mode="ccgp", cat="政府采购-中央"),
]

# 列表项结构（实测 2026-12-04）：
# <li><a href="./cjgg/202612/t20261204_xxx.htm" title="标题">标题</a>
#     <em rel="bxlx">成交公告</em> 发布时间：<em>2026-12-04 15:11</em>
#     地域：<em>内蒙古</em> 采购人：<em>伊金霍洛旗公安局</em></li>
CCGP_ITEM = re.compile(
    r'<li>\s*<a\s+href="([^"]+)"[^>]*?title="([^"]*)"[^>]*>.*?</a>\s*'
    r'<em\s+rel="bxlx">\s*([^<]*?)\s*</em>\s*'
    r'发布时间[:：]\s*<em>([^<]*)</em>'
    r'(?:\s*地域[:：]\s*<em>([^<]*)</em>)?'
    r'(?:\s*采购人[:：]\s*<em>([^<]*)</em>)?', re.S)


AGENT_PREFIX = re.compile(
    r"^.{2,44}?(?:有限公司|有限责任公司|股份有限公司|公司|中心|事务所|研究院|交易平台)关于")
PLATFORM_PREFIX = re.compile(r"^[［【\[][^］】\]]{0,24}[］】\]]")
# 浙江/山东等政采云系把代理机构挂在**标题末尾**：「…征集公告[玉环市公共资源交易中心]」
# 不清掉会让「咨询」「中心」撞词：实测浙江一天 14 条培训命中里 12 条是这么来的。
AGENT_SUFFIX = re.compile(
    r"[［【\[]\s*([^］】\]]{2,30}?)\s*[］】\]]\s*$")


def clean_title(t):
    """
    剥掉标题里的代理机构前缀/后缀与平台前缀。
    ccgp 的标题大量长这样：「中纬工程管理咨询有限公司关于苍南县第三人民医院…项目」
    前缀里的「咨询」「中心」会污染关键词命中，也会把采购人挤到 40 字之外。
    """
    t = _clean(t)
    t = PLATFORM_PREFIX.sub("", t)
    t = AGENT_PREFIX.sub("", t)
    m = AGENT_SUFFIX.search(t)
    if m and re.search(r"公司|中心|事务所|研究院|集团|学院|大学|局|厅|院|校|所|站|平台", m.group(1)) \
            and not re.search(r"磋商|谈判|询价|公开|邀请|竞争|单一|框架|二次|重新", m.group(1)):
        t = t[:m.start()]
    return _clean(_dedupe_ellipsis(t))


def _dedupe_ellipsis(t):
    """
    修「截断版 + 完整版」拼接：河南实测会产出
    「洛阳市预算绩效评... 洛阳市预算绩效评价中心2024年绩效评价评估框架性协议采购...」
    这类标题在报告里重复出现，且让去重 key 对不上。取重复段里最长的那一段。
    """
    parts = [p.strip() for p in re.split(r"\.{3,}|…{1,2}", t)]
    parts = [p for p in parts if len(p) >= 6]
    if len(parts) < 2:
        return t
    keep = []
    for p in parts:
        if any(p[:8] in q for q in parts if len(q) > len(p)):
            continue
        keep.append(p)
    return max(keep, key=len) if keep else t


def parse_ccgp(html, base):
    from urllib.parse import urljoin
    out = []
    for href, title, btype, dt, region, buyer in CCGP_ITEM.findall(html):
        raw = _clean(title)
        title = clean_title(raw)
        if len(title) < 8:
            continue
        m = DATE_PAT.search(dt)
        date = _d(m) if m else ""
        if not date and re.match(r"\d{2}-\d{2}", dt or ""):
            mm = DATE_MD_PAT.search(dt)
            date = _md(mm) if mm else ""
        out.append(dict(title=title[:200], date=date, ts=_clean(dt)[:16], dl="",
                        url=urljoin(base, href), btype=_clean(btype),
                        region=_clean(region), buyer=_clean(buyer), rawtitle=raw[:200]))
    return out


def crawl_ccgp(max_pages=20, since="", workers=6):
    """
    抓 ccgp 列表。index_N.htm 到上限后返回 404/500，抓到空页即停。
    并发抓页，实测串行 6 页 3.3 秒，并发后 20 页约 2–3 秒。
    """
    res = []
    for s in CCGP_SITES:
        urls = [f'{s["url"]}index_{n}.htm' for n in range(1, max_pages + 1)]

        def _one(u):
            try:
                return u, fetch_static(u, timeout=20)
            except Exception:
                return u, ""

        pages = {}
        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            for u, h in ex.map(_one, urls):
                pages[u] = h
        items, seen, used = [], set(), 0
        empty = 0
        stale = 0
        for u in urls:                       # 按页序累加，保证顺序
            h = pages.get(u) or ""
            got = parse_ccgp(h, s["url"]) if h else []
            if not got:
                # 单页抓失败（限流/超时）不能整体放弃——实测 24 页并发时
                # 中间偶有坏页，原来直接 break，24 页只跑出 6 页 120 条。
                empty += 1
                if empty >= 3:               # 连续 3 页空才认定到上限
                    break
                continue
            empty = 0
            used += 1
            for x in got:
                if x["url"] in seen:
                    continue
                seen.add(x["url"])
                items.append(x)
            # 日期止损：实测 ccgp 存在「个别页返回旧缓存」的坑——2026-12-04
            # 抓 /cggg/dfgg/ 时第 11 页返回的是 12-02 的内容，原来用 got[-1]
            # 判断，当场 break，只拿到 11 页 220 条；实际 24 页 460 条，漏 52%。
            # 改法：① 用页内「最大日期」而非末条（防列表乱序/推荐位污染）；
            #       ② 必须连续 3 页都早于 since 才认定真的翻过了窗口。
            _dts = [x["date"] for x in got if x.get("date")]
            _pmax = max(_dts) if _dts else ""
            if since and _pmax and _pmax < since:
                stale += 1
                if stale >= 3:
                    break
            else:
                stale = 0
        items.sort(key=lambda x: x["date"] or "", reverse=True)
        res.append(dict(site=s, items=items, note=f"{used}页", sec=0))
        _ts = [x["ts"] for x in items if x.get("ts")]
        span = f"{_ts[-1]} ~ {_ts[0]}" if _ts else "—"
        print(f'  [{s["id"]}] {s["name"]:<22}{len(items):>5} 条  {used}页  {span}', flush=True)
    return res


# ============================================================
# 六、筛选
# ============================================================
def match_train(title, kws, neg):
    if not kws:
        return []
    hits = [k for k in kws if k in title]
    if not hits:
        return []
    if any(n in title for n in neg):
        return []
    if NOISE.search(title):
        return []
    if not BID_REQ.search(title):
        return []
    return hits

# ============================================================
# 七、详情页补充：资质审查 / 截止日 / 预算 / 采购人
#
# 方案 3.1(3) 要求读公告正文的「供应商资格要求」，命中我方不具备的硬性资质
# 就剔除——目的很明确：不要等销售跟进完才发现投不了标。
# 只对保留池/待定池的少量条目抓详情，成本可控。
# ============================================================
BUDGET_RE = re.compile(
    r"(?:预算金额|采购预算|项目预算|最高限价|控制价|招标控制价|预算价|"
    r"合同估算价|采购估算价|预计采购金额)([^\d]{0,16})([\d,，\.]+)\s*(万元|万|元)?")
BUYER_RE = re.compile(
    # 「招 标 人：」字间带空格极常见，前缀允许空格
    r"(?:采\s*购\s*人|采\s*购\s*单\s*位|招\s*标\s*人|招\s*标\s*单\s*位|建\s*设\s*单\s*位)"
    r"(?:名\s*称)?[:：\s]{0,6}"
    r"([^\n，,。；;|]{2,40}(?:有限公司|股份有限公司|有限责任公司|集团有限公司|公司|集团|"
    r"局|厅|委|办|院|校|中心|事业部|分行|支行|分公司|管理处|办公室))"
    r"(?=[\s，,。；;|]|$)")
BUYER_BAD = re.compile(r"(主体责任|穿透式|监管|要求|应当|必须|负责|按照|以下|上述)")


def abs_url(u, base=""):
    """相对链接补全。中国铁塔等站返回 /zgtt/... 这种相对路径。"""
    from urllib.parse import urljoin
    if not u:
        return ""
    if u.startswith("http"):
        return u
    return urljoin(base or "", u)


def detail_text(html):
    """详情页 HTML → 纯文本。去掉导航行，正文保留换行便于定位证据句。"""
    lines = [x for x in html_to_lines(html) if x and not NAV_NOISE.match(x)]
    return "\n".join(lines)[:90000]


def extract_fields(text):
    """
    从详情正文抽取投标关键字段。
    截止日优先取「投标截止/开标时间」附近的日期，拿不到才退回第一个日期。
    """
    dl, budget, buyer = "", "", ""
    for m in DATE_PAT.finditer(text):
        ctx = text[max(0, m.start() - 46): m.start()]
        if DEADLINE_LABEL.search(ctx):
            dl = _d(m)
            break
    mb = BUDGET_RE.search(text)
    if mb:
        unit = mb.group(3) or ("万元" if "万" in mb.group(1) else "元")
        budget = f"{mb.group(2).replace(' ', '')}{unit}"[:20]
    # 「招 标 人：XX学院」这种字间带空格的写法很常见，字段匹配走去空格副本
    flat = re.sub(r"[\s\u00a0\u3000]+", "", text)
    if not budget:
        mb = BUDGET_RE.search(flat)
        if mb:
            unit = mb.group(3) or ("万元" if "万" in mb.group(1) else "元")
            budget = f"{mb.group(2)}{unit}"[:20]
    for src in (text, flat):
        mu = BUYER_RE.search(src)
        if mu and not BUYER_BAD.search(mu.group(1)):
            buyer = _clean(mu.group(1))[:40]
            break
    return dl, budget, buyer


def body_is_bid(text):
    """
    正文是否够格做资质判断。
    只看长度不够，只看「投标人/供应商」也不够——安徽站的导航条里就有
    「投标人」「供应商」「中标」字样，实测 2008 字全是导航却被判成正文，
    拿它审资质会得出「没有资质问题」的假结论。
    改用公告正文独有的结构性词（资格/截止/递交/预算金额/评审办法…），至少命中 3 个。
    """
    if not text or len(text) < 250:
        return False
    marks = ("资格", "截止", "递交", "报名", "预算金额", "最高限价", "评审办法",
             "联系方式", "响应文件", "采购需求", "合同履行", "开标时间", "评标")
    return sum(1 for m in marks if m in text) >= 3


def fetch_render_batch(urls, timeout=40000):
    """
    一个浏览器实例批量取详情页正文，返回 {url: text}。
    **必须取最长 frame 的 inner_text**：政采云等站把正文塞在 about:blank 的 iframe 里，
    page.content() 只拿顶层文档，正文会全部丢失（实测 391 字 vs 1762 字）。
    """
    out = {}
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return out
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True,
                                     args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1500, "height": 1600},
                                  locale="zh-CN", user_agent=UA)
        page = ctx.new_page()
        page.set_default_timeout(timeout)
        for u in urls:
            best = ""
            try:
                page.goto(u, wait_until="domcontentloaded", timeout=timeout)
                page.wait_for_timeout(1800)
                for fr in page.frames:
                    try:
                        t = fr.inner_text("body") or ""
                    except Exception:
                        t = ""
                    if len(t) > len(best):
                        best = t
            except Exception:
                best = ""
            out[u] = best
        try:
            browser.close()
        except Exception:
            pass
    return out


def enrich_details(rows, base_map=None, allow_render=True):
    """
    给保留/待定条目回填 body / dl / budget / buyer，原地修改。
    先用并发静态请求；正文太短（SPA 或 JS 渲染站）的再用浏览器补。
    """
    base_map = base_map or {}
    stat = dict(tried=len(rows), static=0, render=0, fail=0, nolink=0)
    todo = []
    for r in rows:
        u = abs_url(r.get("url", ""), base_map.get(r.get("platform", ""), ""))
        r["absurl"] = u
        if not u.startswith("http"):
            stat["nolink"] += 1
            continue
        todo.append(r)
    if not todo:
        return stat

    def _one(r):
        try:
            h = fetch_static(r["absurl"], timeout=18)
            return r, detail_text(h)
        except Exception:
            return r, ""

    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for r, txt in ex.map(_one, todo):
            if len(txt) >= 260:
                r["body"] = txt
                stat["static"] += 1
            else:
                r["body"] = txt

    short = [r for r in todo if not body_is_bid(r.get("body") or "")]
    if allow_render and short:
        got = fetch_render_batch([r["absurl"] for r in short[:20]])
        for r in short[:20]:
            txt = re.sub(r"\n{2,}", "\n", got.get(r["absurl"], ""))[:90000]
            if len(txt) > len(r.get("body") or ""):
                r["body"] = txt
                stat["render"] += 1

    for r in todo:
        body = r.get("body") or ""
        r["body_ok"] = body_is_bid(body)          # 正文是否够用来做资质判断
        if not r["body_ok"]:
            stat["fail"] += 1
        dl, budget, buyer = extract_fields(body)
        if dl and not r.get("dl"):
            r["dl"] = dl
        if budget:
            r["budget"] = budget
        if buyer:
            r["buyer"] = buyer
    return stat


def apply_deep(pools, reject_stat, base_map=None):
    """对保留/待定池做正文级资质审查，命中我方不具备的硬资质就移入剔除池。"""
    targets = pools["keep"] + pools["pending"]
    if not targets:
        return dict(tried=0, static=0, render=0, fail=0, nolink=0, qual=0, checked=0, unchecked=0)
    stat = enrich_details(targets, base_map)
    keep, pend, qual, checked = [], [], 0, 0
    for bucket, src in (("keep", pools["keep"]), ("pending", pools["pending"])):
        for r in src:
            if not r.get("body_ok"):
                # 正文取不到就**不下结论**：既不说它能投，也不说它投不了。
                r["qual_state"] = "未核"
                (keep if bucket == "keep" else pend).append(r)
                continue
            checked += 1
            res = R.classify(r["title"], r.get("body", ""), deep=True,
                             deadline=r.get("dl") or "")
            r["deep"] = True
            r["qual_state"] = "已审"
            r["score"] = res.get("score", r.get("score"))
            if res["status"] == "reject":
                r["stage"] = res.get("stage", "深度复核")
                r["cat"] = res.get("cat", "")
                r["reason"] = res.get("reason", "")
                pools["reject"].append(r)
                key = res.get("cat") or res.get("stage") or "深度复核"
                reject_stat[key] = reject_stat.get(key, 0) + 1
                if res.get("stage") == "资质审查":
                    qual += 1
            elif res["status"] == "pending":
                if res.get("stage") == "歧义词":
                    r["reason"] = res.get("reason", r.get("reason"))
                pend.append(r)
            else:
                keep.append(r)
    pools["keep"], pools["pending"] = keep, pend
    stat["qual"] = qual
    stat["checked"] = checked
    stat["unchecked"] = len(targets) - checked
    return stat


# ============================================================
# 八、输出
# ============================================================
def build_pools(results, date, days=30, mode="train", extra_kws=None):
    """
    把全量条目按规则分成 保留池 / 待定池 / 剔除池。
    mode="train"   用《招投标信息 AI 筛选方案》的业务口径（默认）
    mode="keyword" 退化为纯关键词匹配（--kw 自定义时使用）
    """
    from datetime import datetime, timedelta
    try:
        floor = (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")
    except Exception:
        floor = "0000-00-00"

    pools = dict(keep=[], pending=[], reject=[])
    reject_stat = {}
    all_items = []

    for r in results:
        s = r["site"]
        for it in r["items"]:
            eff = it.get("date") or it.get("dl") or ""      # 没发布日就用截止日兜底
            row = dict(platform=s["name"], cat=s["cat"], mode=s["mode"],
                       base=s.get("url", ""), eff=eff, **it)
            all_items.append(row)
            if eff and eff < floor:
                continue

            if mode == "keyword":
                h = match_train(it["title"], extra_kws or [], DEF_NEG)
                if h:
                    pools["keep"].append(dict(**row, groups="自定义关键词",
                                              kw="、".join(h), score=-1,
                                              stage="关键词", reason="命中自定义词"))
                continue

            res = R.classify(it["title"], it.get("body", ""), deep=False,
                             deadline=it.get("dl") or "")
            rec = dict(**row, groups="、".join(res.get("groups") or []),
                       kw=res.get("reason", ""), score=res.get("score", 0),
                       stage=res.get("stage", ""), reason=res.get("reason", ""),
                       scoredetail=res.get("scoredetail"))
            pools[res["status"]].append(rec)
            if res["status"] == "reject":
                key = res.get("cat") or res.get("stage") or "其他"
                reject_stat[key] = reject_stat.get(key, 0) + 1

    return all_items, pools, reject_stat


def audit_misses(pools):
    """
    遗漏体检——直接回答「这套规则会不会漏」。
    挑出三类最可能被误杀 / 需要人工确认的条目。
    """
    out = dict(
        generic_training=[],   # 只含“培训”类泛词、但被计分剔除
        weak_only=[],          # 只命中歧义词，已降级到待定
        conflict=[],           # 同时命中保留词与剔除词
    )
    for x in pools["reject"]:
        t = x["title"]
        if x.get("stage") == "计分" and re.search(r"(培训|课程|讲师|师资|研修|学习|授课|教学)", t):
            out["generic_training"].append(x)
    for x in pools["pending"]:
        if x.get("stage") == "歧义词":
            out["weak_only"].append(x)
    # 冲突检测：跨池比对标题
    keep_titles = {x["title"] for x in pools["keep"]}
    for x in pools["reject"]:
        if x["title"] in keep_titles:
            out["conflict"].append(x)
    return out


def write_report(date, results, kws, outdir, days=30, mode="train", extra_kws=None,
                 window=1, deep=True):
    from datetime import datetime, timedelta
    os.makedirs(outdir, exist_ok=True)
    all_items, pools, reject_stat = build_pools(results, date, days, mode, extra_kws)
    today_items = [x for x in all_items if x["date"] == date]

    # 正文级资质审查（方案 3.1(3)）：只发生在保留/待定池，条数少、代价可控。
    dstat = dict(tried=0, static=0, render=0, fail=0, nolink=0, qual=0)
    if deep and mode == "train":
        base_map = {s["name"]: s["url"] for s in SITES}
        for s in results:
            base_map.setdefault(s["site"]["name"], s["site"].get("url", ""))
        dstat = apply_deep(pools, reject_stat, base_map)
        if dstat["tried"]:
            print(f"  详情页回填：{dstat['tried']} 条 → 静态 {dstat['static']} / "
                  f"渲染 {dstat['render']}｜已审 {dstat.get('checked', 0)} "
                  f"未核 {dstat.get('unchecked', 0)}｜资质剔除 {dstat['qual']}")
        # 正文太长，落库只留前 500 字作证据
        for lst in (pools["keep"], pools["pending"]):
            for r in lst:
                if r.get("body"):
                    r["body"] = r["body"][:500]

    audit = audit_misses(pools)

    # 窗口口径：window=1 即「当天」，window=7 即「近 7 天含当天」
    span = (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=max(1, window) - 1)).strftime("%Y-%m-%d")

    def _eff(x):
        """有效日期：发布日期优先，没有就用投标截止日兜底（人保e采等站只给截止日）。"""
        return x.get("date") or x.get("dl") or ""

    def _inwin(lst):
        """窗口内条目。日期缺失的不丢弃——投标场景下宁可多看一眼，也不能漏。"""
        return [x for x in lst if _eff(x) and _eff(x) >= span]

    def _nodate(lst):
        return [x for x in lst if not _eff(x)]

    keep_t, pend_t = _inwin(pools["keep"]), _inwin(pools["pending"])
    keep_nd, pend_nd = _nodate(pools["keep"]), _nodate(pools["pending"])

    json.dump(dict(date=date, window=window, span=span, mode=mode, keywords=extra_kws or [],
                   sites_ok=len(results), total=len(all_items),
                   today=len(today_items), inwin=len([x for x in all_items if _eff(x) and _eff(x) >= span]),
                   keep=pools["keep"], pending=pools["pending"], reject=pools["reject"],
                   reject_stat=reject_stat, detail_stat=dstat, items=all_items,
                   blocked={str(k): v for k, v in BLOCKED.items()}),
              open(os.path.join(outdir, f"bid_{date}.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    title = f"招投标情报周报 · {span} ~ {date}" if window > 1 else f"招投标情报日报 · {date}"
    # 全国源覆盖时段：ccgp 列表只留最近 500 条≈半天，一天跑一次会漏掉更早的部分。
    # 把「这次跑到几点」写进报告，才能判断有没有断层。
    ccgp_cov, ccgp_n = "", 0
    n_zcy = n_prov = n_named = 0
    for r in results:
        m, c = r["site"].get("mode"), r["site"].get("cat")
        if m == "ccgp":
            ts = [x.get("ts") for x in r["items"] if x.get("ts")]
            ccgp_n += len(r["items"])
            if ts and (not ccgp_cov or ts[0] > ccgp_cov.split(" ~ ")[1]):
                ccgp_cov = f"{ts[-1]} ~ {ts[0]}"
        elif m == "zcy":
            n_zcy += len(r["items"])
        elif c == "省级政采":
            n_prov += len(r["items"])
        else:
            n_named += len(r["items"])
    src_line = (f"**采集范围**：{len(results)} 个源｜名单站 {n_named} · "
                f"省级政采 {n_prov + n_zcy} · 全国源 {ccgp_n} 条  ")

    # ---------- 源健康度：整类归零必须写进报告 ----------
    # 教训（2026-12-04）：别人机器上渲染内核不可用，30 个源静默返回 0 条，
    # 报告看起来一切正常，只是总量从 4000+ 掉到 1152，靠人对数字才能发现。
    # 这里主动报警，让「抓取不完整」自曝，而不是等用户比对。
    _zh = {s["id"] for s in ZCY_BROWSER_SITES}
    _groups = [
        ("浏览器渲染", lambda r: r["site"].get("mode") == "render",
         "多半是 Chrome 内核不可用，跑 python scripts/doctor.py 确认"),
        ("政采云接口", lambda r: r["site"].get("mode") == "zcy" and r["site"]["id"] not in _zh,
         "多半是 IP 限流或 proto 配错（上海/湖南/山西必须 http）"),
        ("政采云 JS 通道", lambda r: r["site"].get("mode") == "zcy" and r["site"]["id"] in _zh,
         "该通道要起浏览器，确认 Chrome 可用"),
        ("全国政采", lambda r: r["site"].get("mode") == "ccgp",
         "ccgp 对同 IP 高频抓取会拦，等几小时再试"),
        ("静态直采", lambda r: r["site"].get("mode") == "static",
         "静态站整类归零通常是本机网络/DNS 问题"),
    ]
    _alert = []
    for _label, _fn, _hint in _groups:
        _ns = [len(r["items"]) for r in results if _fn(r)]
        if _ns and sum(_ns) == 0:
            _alert.append(f"**{_label} {len(_ns)} 个源全部返回 0 条** —— {_hint}")
    _zero_names = [r["site"]["name"] for r in results if not r["items"]]
    if _zero_names and not _alert:
        _show = "、".join(_zero_names[:8]) + ("…" if len(_zero_names) > 8 else "")
        _alert.append(f"**{len(_zero_names)} 个源返回 0 条**：{_show}")
    L = [f"# {title}", "", src_line]
    if _alert:
        L += ["", "> ⚠️ **本轮抓取不完整，条数不可用于对比历史**"]
        L += [f"> {a}" for a in _alert]
    if ccgp_cov:
        L += ["", f"**全国源覆盖时段**：{ccgp_cov}"]
    L += ["",
          f"**窗口内抓到**：{len([x for x in all_items if _eff(x) and _eff(x) >= span])} 条"
          f"（当日 {len(today_items)} 条）  ",
          f"**筛选口径**：{'企业培训业务规则（准入→剔除→保留→计分）' if mode == 'train' else '自定义关键词'}  ", ""]

    # ---------- 保留池 ----------
    L += ["## 一、保留池（可直接跟进）", "",
          f"窗口内 **{len(keep_t)}** 条"
          + (f"｜已读正文审资质 {sum(1 for x in keep_t if x.get('qual_state') == '已审')} 条，"
             f"未取到正文 {sum(1 for x in keep_t if x.get('qual_state') != '已审')} 条"
             if keep_t else ""), ""]
    if keep_t:
        L += ["| 发布 | 截止 | 预算 | 平台 | 标题 | 资质 | 得分 |",
              "|---|---|---|---|---|---|---|"]
        _k = sorted(keep_t, key=_eff, reverse=True)   # 先日期新→旧
        _k = sorted(_k, key=lambda x: -(x.get("score") or 0))         # 再分数高→低
        _k = sorted(_k, key=lambda x: x.get("dl") or "9999-99-99")    # 快截止的排最前
        for h in _k:
            L.append(f'| {h.get("date") or "—"} | {h.get("dl") or "—"} '
                     f'| {h.get("budget") or "—"} | {h["platform"]} '
                     f'| [{h["title"]}]({h["url"]}) '
                     f'| {h.get("qual_state") or "未核"} | {h["score"]} |')
    else:
        L.append("_窗口内无保留线索。_")
    if keep_nd:
        L += ["", f"**日期待确认（列表页未带日期，需点开看截止时间）{len(keep_nd)} 条**", ""]
        for h in keep_nd:
            L.append(f'- [{h["title"]}]({h["url"]}) — {h["platform"]}｜{h["reason"]}')
    L.append("")

    # ---------- 待定池 ----------
    L += ["## 二、待定池（建议人工扫一眼）", "",
          f"窗口内 **{len(pend_t)}** 条", ""]
    if pend_t:
        L += ["| 发布 | 截止 | 预算 | 平台 | 标题 | 待定原因 | 得分 |",
              "|---|---|---|---|---|---|---|"]
        _p = sorted(pend_t, key=_eff, reverse=True)
        for h in sorted(_p, key=lambda x: -(x.get("score") or 0)):
            L.append(f'| {h.get("date") or "—"} | {h.get("dl") or "—"} '
                     f'| {h.get("budget") or "—"} | {h["platform"]} '
                     f'| [{h["title"]}]({h["url"]}) | {h["reason"]} | {h["score"]} |')
    else:
        L.append("_窗口内无待定线索。_")
    if pend_nd:
        L += ["", f"**日期待确认 {len(pend_nd)} 条**", ""]
        for h in pend_nd:
            L.append(f'- [{h["title"]}]({h["url"]}) — {h["platform"]}｜{h["reason"]}')
    L.append("")

    # ---------- 遗漏体检 ----------
    L += ["## 三、遗漏体检（这套规则最可能漏掉什么）", ""]
    g, w = audit["generic_training"], audit["weak_only"]
    L.append(f"- **只含泛词「培训/课程/师资」但被计分剔除**：{len(g)} 条")
    L.append(f"- **仅命中歧义词、已降级待定**：{len(w)} 条")
    L.append(f"- **保留词与剔除词冲突**：{len(audit['conflict'])} 条")
    L.append("")
    if g:
        L += ["### 3.1 泛词培训（最需要人工确认的一类）", "",
              f"这类标题里确实是「培训」，但既没命中 {len(R.KEEP_BIZ)} 组业务词，也没拿到交付形态分和主题分。"
              "方案第 3.2 条要求「仅泛化培训一词不计分」，所以它们被剔除——**这是设计如此，不是 bug**。",
              "", "| 日期 | 平台 | 标题 | 计分明细 |", "|---|---|---|---|"]
        for h in g[:40]:
            sd = h.get("scoredetail") or {}
            det = " ".join(f"{k}{v}" for k, v in (sd.get("detail") or {}).items())
            L.append(f'| {h["date"] or "—"} | {h["platform"]} | [{h["title"]}]({h["url"]}) | {det} |')
        L.append("")

    # ---------- 剔除统计 ----------
    L += ["## 四、剔除统计（按原因）", "", "| 剔除原因 | 条数 |", "|---|---|"]
    for k, v in sorted(reject_stat.items(), key=lambda x: -x[1]):
        L.append(f"| {k} | {v} |")
    L += ["", ""]

    # ---------- 资质审查明细 ----------
    qrej = [x for x in pools["reject"] if x.get("stage") == "资质审查"]
    nchk, nun = dstat.get("checked", 0), dstat.get("unchecked", 0)
    L += ["### 资质审查（正文级）", "",
          f"保留池+待定池共 {dstat['tried']} 条，读到正文并完成审查 **{nchk}** 条，"
          f"正文未取到 **{nun}** 条（未核，不代表没有问题）。", ""]
    if qrej:
        L += [f"其中 **{len(qrej)}** 条：标题看着能投，读到正文的供应商资格要求才发现投不了。", "",
              "| 平台 | 标题 | 不具备的资质 | 正文原句 |", "|---|---|---|---|"]
        for h in qrej:
            ev = (h.get("reason") or "").split("｜")[-1][:80]
            cat = (h.get("reason") or "").split("｜")[0][:24]
            L.append(f'| {h["platform"]} | [{h["title"][:40]}]({h["url"]}) | {cat} | {ev} |')
    elif dstat["tried"]:
        L.append(f"已读正文的 {nchk} 条**未见**我方不具备的硬性资质要求。")
    else:
        L.append("_本期无保留/待定条目，未触发正文审查。_")
    L += ["", ""]

    # ---------- 采集量 ----------
    L += ["## 五、各平台采集量", "", "| 平台 | 今日 | 总数 | 方式 |", "|---|---|---|---|"]
    for r in sorted(results, key=lambda x: -len([i for i in x["items"] if i["date"] == date])):
        t = len([i for i in r["items"] if i["date"] == date])
        L.append(f'| {r["site"]["name"]} | {t} | {len(r["items"])} | {r["site"]["mode"]} |')

    L += ["", "## 附注：已排除平台", ""]
    for k, v in BLOCKED.items():
        L.append(f"- **#{k}** {v}")

    md = "\n".join(L)
    fname = f"招投标周报_{span}_{date}.md" if window > 1 else f"招投标日报_{date}.md"
    path = os.path.join(outdir, fname)
    open(path, "w", encoding="utf-8").write(md)
    print(f"\n报告已生成：{path}")
    print(f"窗口 {span}~{date}（{len(results)} 家平台）共 {len([x for x in all_items if _eff(x) and _eff(x) >= span])} 条"
          f" → 保留 {len(keep_t)} / 待定 {len(pend_t)}"
          f" / 剔除 {len(_inwin(pools['reject']))}"
          + (f" / 日期缺失 保留{len(keep_nd)}·待定{len(pend_nd)}" if (keep_nd or pend_nd) else ""))
    return path, pools["keep"]


# ============================================================
# 八、入口
# ============================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=time.strftime("%Y-%m-%d"))
    ap.add_argument("--mode", default="train", choices=["train", "keyword"],
                    help="train=企业培训业务规则（默认）；keyword=纯关键词")
    ap.add_argument("--preset", default="培训", choices=list(PRESETS) + ["无"])
    ap.add_argument("--kw", default="", help="自定义关键词，逗号分隔；给了就自动切 keyword 模式")
    ap.add_argument("--sites", default="")
    ap.add_argument("--static-only", action="store_true")
    ap.add_argument("--render-only", action="store_true")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--out", default="bid_out")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--window", type=int, default=1,
                    help="报告窗口天数：1=当天日报，7=近7天周报（含当天）。会同时作为筛选日期下限")
    ap.add_argument("--scroll", type=int, default=8, help="每站向下滚动次数（越大覆盖越深，越慢）")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--rules", action="store_true", help="打印筛选规则词表规模后退出")
    ap.add_argument("--ccgp-pages", type=int, default=25,
                    help="中国政府采购网抓多少页（每页 20 条；实测列表上限 25 页≈1 天全量）")
    ap.add_argument("--no-ccgp", action="store_true",
                    help="不抓中国政府采购网（只跑名单站）")
    ap.add_argument("--no-prov", action="store_true",
                    help="不抓省级政府采购平台（6 省静态 + 政采云接口）")
    ap.add_argument("--no-deep", action="store_true",
                    help="跳过正文级资质审查（不抓详情页，快但会漏「投不了」的标）")
    ap.add_argument("--from-cache", default="", metavar="JSON",
                    help="不重新抓取，直接用上次的 bid_YYYY-MM-DD.json 重算筛选（调规则时用）")
    a = ap.parse_args()

    if a.rules:
        st = R.stats()
        print(f"准入门槛词：{st.get('gate', '?')} 个")
        print(f"公告类型排除词：{st['reject_type']} 个")
        print(f"业务内容排除词：{st['reject_biz']} 个")
        for k, v in st["reject_biz_groups"].items():
            print(f"    {k:<22}{v}")
        print(f"业务保留词：{st['keep_biz']} 个")
        for k, v in st["keep_biz_groups"].items():
            print(f"    {k:<22}{v}")
        print(f"资质审查类别：{st['qual_cats']} 类")
        return

    if a.list:
        print(f"名单站 {len(SITES)} 家：")
        for s in SITES:
            print(f'  [{s["id"]:>2}] {s["name"]:<24} {s["mode"]:<7} {s["cat"]}')
        print(f"\n省级政采·静态直采 {len(PROV_SITES)} 家：")
        for s in PROV_SITES:
            print(f'  [{s["id"]:>2}] {s["name"]:<24} {s["mode"]:<7} {s["url"]}')
        print(f"\n省级政采·政采云接口 {len(ZCY_SITES)} 家：")
        for s in ZCY_SITES:
            print(f'  [{s["id"]:>2}] {s["name"]:<24} zcy     {"分类 " + str(len(s["cats"])) + " 项"}  {s.get("proto", "https")}://{s["host"]}')
        print(f"\n省级政采·政采云接口（需过 JS 挑战，走浏览器）{len(ZCY_BROWSER_SITES)} 家：")
        for s in ZCY_BROWSER_SITES:
            print(f'  [{s["id"]:>2}] {s["name"]:<24} zcy-js  {"分类 " + str(len(s["cats"])) + " 项"}  {s.get("proto", "https")}://{s["host"]}')
        print(f"\n全国政府采购网 {len(CCGP_SITES)} 个：")
        for s in CCGP_SITES:
            print(f'  [{s["id"]:>3}] {s["name"]:<24} {s["mode"]:<7} {s["url"]}')
        _tot = len(SITES) + len(PROV_SITES) + len(ZCY_SITES) + len(ZCY_BROWSER_SITES) + len(CCGP_SITES)
        print(f"\n合计信息源 {_tot} 个（名单站 {len(SITES)} + 省级 {len(PROV_SITES) + len(ZCY_SITES) + len(ZCY_BROWSER_SITES)} + 全国 {len(CCGP_SITES)}）")
        print(f"\n已排除 {len(BLOCKED)} 家：")
        for k, v in BLOCKED.items():
            print(f"  [{k:>2}] {v}")
        return

    mode = "keyword" if a.kw else a.mode
    extra = [k.strip() for k in a.kw.split(",") if k.strip()] if a.kw else \
            ([] if a.preset == "无" else PRESETS[a.preset])

    # ---- 缓存重放：只调规则、不重抓 ----
    if a.from_cache:
        cache = json.load(open(a.from_cache, encoding="utf-8"))
        by_site = {}
        for it in cache.get("items", []):
            key = it["platform"]
            by_site.setdefault(key, dict(
                site=dict(name=key, cat=it.get("cat", ""), mode=it.get("mode", "")),
                items=[]))
            by_site[key]["items"].append(dict(
                title=it["title"], date=it.get("date", ""), dl=it.get("dl", ""),
                url=it.get("url", ""), train=it.get("train", False)))
        results = list(by_site.values())
        print(f"缓存重放：{len(results)} 家 / {len(cache.get('items', []))} 条\n")
        write_report(a.date, results, extra, a.out, max(a.days, a.window), mode=mode,
                     extra_kws=extra, window=a.window, deep=not a.no_deep)
        return

    pool = SITES + ([] if a.no_prov else PROV_SITES)
    todo = pool
    if a.sites:
        want = {int(x) for x in a.sites.split(",") if x.strip()}
        todo = [s for s in pool if s["id"] in want]
    if a.static_only:
        todo = [s for s in todo if s["mode"] == "static"]
    if a.render_only:
        todo = [s for s in todo if s["mode"] == "render"]

    print(f"日期 {a.date} | 口径 {'业务规则' if mode == 'train' else '关键词 ' + ','.join(extra)} "
          f"| 站点 {len(todo)} 家\n")
    st = [s for s in todo if s["mode"] == "static"]
    rd = [s for s in todo if s["mode"] == "render"]
    zc = [] if a.no_prov else [s for s in ZCY_SITES if not a.sites or s["id"] in {int(x) for x in a.sites.split(",") if x.strip()}]
    zcb = [] if a.no_prov else [s for s in ZCY_BROWSER_SITES if not a.sites or s["id"] in {int(x) for x in a.sites.split(",") if x.strip()}]

    results = []
    if not a.no_ccgp:
        from datetime import datetime as _dt, timedelta as _td
        try:
            _since = (_dt.strptime(a.date, "%Y-%m-%d")
                      - _td(days=max(1, a.window) - 1)).strftime("%Y-%m-%d")
        except Exception:
            _since = a.date
        print("— 中国政府采购网（全国，无验证）—")
        try:
            results += crawl_ccgp(max_pages=a.ccgp_pages, since=_since, workers=6)
        except Exception as e:
            print(f"  !! ccgp 采集失败：{type(e).__name__} {e}")
    if zc:
        from datetime import datetime as _dt2, timedelta as _td2
        try:
            _since2 = (_dt2.strptime(a.date, "%Y-%m-%d")
                       - _td2(days=max(1, a.window) - 1)).strftime("%Y-%m-%d")
        except Exception:
            _since2 = a.date
        print("— 政采云省级平台（JSON 接口）—")
        try:
            results += crawl_zcy(zc, _since2, a.date)
        except Exception as e:
            print(f"  !! 政采云采集失败：{type(e).__name__} {e}")
    if zcb:
        from datetime import datetime as _dt3, timedelta as _td3
        try:
            _since3 = (_dt3.strptime(a.date, "%Y-%m-%d")
                       - _td3(days=max(1, a.window) - 1)).strftime("%Y-%m-%d")
        except Exception:
            _since3 = a.date
        print("— 政采云省级平台（需过 JS 挑战，走浏览器）—")
        try:
            results += crawl_zcy_browser(zcb, _since3, a.date)
        except Exception as e:
            print(f"  !! 政采云浏览器通道失败：{type(e).__name__} {e}")
    if st:
        print("— 静态采集 —")
        results += crawl_static(st)
    if rd:
        print("— 浏览器渲染采集 —")
        try:
            results += crawl_render(rd, a.date, headless=not a.headed, max_scroll=a.scroll)
        except ImportError:
            print("!! 未安装 playwright，跳过渲染站。执行：pip install playwright")
    write_report(a.date, results, extra, a.out, max(a.days, a.window), mode=mode,
                 extra_kws=extra, window=a.window, deep=not a.no_deep)

if __name__ == "__main__":
    main()
