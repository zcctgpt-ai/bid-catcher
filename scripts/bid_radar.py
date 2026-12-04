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

def parse_lines(lines, anchors):
    out = []
    n = len(lines)
    for i, ln in enumerate(lines):
        t = _clean(ln)
        if not (10 <= len(t) <= 200) or not BID_REQ.search(t) or NAV_NOISE.match(t):
            continue
        if re.fullmatch(r"[\d\s\-/\.年月日:]+", t):
            continue
        m = DATE_PAT.search(t)
        date = _d(m) if m else ""
        if not date:
            for j in range(max(0, i - 3), min(n, i + 4)):
                if j == i:
                    continue
                mm = DATE_PAT.search(lines[j])
                if mm and len(_clean(lines[j])) <= 24:
                    date = _d(mm)
                    break
        title = _clean(DATE_PAT.sub("", t))
        if len(title) < 10:
            continue
        url = ""
        for at, ah in anchors:
            if at and (at in t or t in at) and len(at) > 8:
                url = ah
                break
        out.append(dict(title=title[:200], date=date, url=url))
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
    seen, res = set(), []
    for it in items:
        k = re.sub(r"[\s\W]", "", it["title"])[:26]
        if len(k) < 8 or k in seen:
            continue
        seen.add(k)
        res.append(it)
    res.sort(key=lambda x: (x["date"] or "0000-00-00"), reverse=True)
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

def crawl_render(sites, date, headless=True):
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
                page.wait_for_timeout(7000)
                try:
                    page.mouse.wheel(0, 2500)
                    page.wait_for_timeout(2500)
                except Exception:
                    pass
                items = extract_page(page)
                note = "首页"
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
            print(f'  [{s["id"]:>2}] {s["name"][:20]:<22} {len(items):>4} 条  {note}', flush=True)
    return res

def crawl_static(sites):
    def one(s):
        try:
            html = fetch_static(s["url"])
            items = merge(parse_rows(html, s["url"]) + parse_links(html, s["url"]))
        except Exception:
            items = []
        return dict(site=s, items=items, note="static", sec=0)
    out = []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(one, sites):
            out.append(r)
            print(f'  [{r["site"]["id"]:>2}] {r["site"]["name"][:20]:<22} {len(r["items"]):>4} 条  static', flush=True)
    return out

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
# 七、输出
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
            row = dict(platform=s["name"], cat=s["cat"], mode=s["mode"], **it)
            all_items.append(row)
            if it.get("date") and it["date"] < floor:
                continue

            if mode == "keyword":
                h = match_train(it["title"], extra_kws or [], DEF_NEG)
                if h:
                    pools["keep"].append(dict(**row, groups="自定义关键词",
                                              kw="、".join(h), score=-1,
                                              stage="关键词", reason="命中自定义词"))
                continue

            res = R.classify(it["title"], it.get("body", ""), deep=False)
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


def write_report(date, results, kws, outdir, days=30, mode="train", extra_kws=None):
    os.makedirs(outdir, exist_ok=True)
    all_items, pools, reject_stat = build_pools(results, date, days, mode, extra_kws)
    today_items = [x for x in all_items if x["date"] == date]
    audit = audit_misses(pools)

    def _today(lst):
        return [x for x in lst if x["date"] == date]

    keep_t, pend_t = _today(pools["keep"]), _today(pools["pending"])

    json.dump(dict(date=date, mode=mode, keywords=extra_kws or [],
                   sites_ok=len(results), total=len(all_items),
                   today=len(today_items),
                   keep=pools["keep"], pending=pools["pending"], reject=pools["reject"],
                   reject_stat=reject_stat, items=all_items,
                   blocked={str(k): v for k, v in BLOCKED.items()}),
              open(os.path.join(outdir, f"bid_{date}.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    L = [f"# 招投标情报日报 · {date}", "",
         f"**采集范围**：{len(results)} 家平台  ",
         f"**今日抓到**：{len(today_items)} 条  ",
         f"**筛选口径**：{'企业培训业务规则（剔除→保留→计分）' if mode == 'train' else '自定义关键词'}  ", ""]

    # ---------- 保留池 ----------
    L += ["## 一、保留池（可直接跟进）", "",
          f"今日 **{len(keep_t)}** 条 / 近 {days} 天 **{len(pools['keep'])}** 条", ""]
    if keep_t:
        L += ["| 日期 | 平台 | 标题 | 命中依据 | 得分 |", "|---|---|---|---|---|"]
        for h in sorted(keep_t, key=lambda x: (x["date"] or "0"), reverse=True):
            L.append(f'| {h["date"] or "—"} | {h["platform"]} | [{h["title"]}]({h["url"]}) '
                     f'| {h["reason"]} | {h["score"]} |')
    else:
        L.append("_今日无保留线索。_")
    L.append("")

    # ---------- 待定池 ----------
    L += ["## 二、待定池（建议人工扫一眼）", "",
          f"今日 **{len(pend_t)}** 条", ""]
    if pend_t:
        L += ["| 日期 | 平台 | 标题 | 待定原因 | 得分 |", "|---|---|---|---|---|"]
        for h in sorted(pend_t, key=lambda x: -(x.get("score") or 0)):
            L.append(f'| {h["date"] or "—"} | {h["platform"]} | [{h["title"]}]({h["url"]}) '
                     f'| {h["reason"]} | {h["score"]} |')
    else:
        L.append("_今日无待定线索。_")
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
              "这类标题里确实是「培训」，但既没命中 74 个业务词，也没拿到交付形态分和主题分。"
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

    # ---------- 采集量 ----------
    L += ["## 五、各平台采集量", "", "| 平台 | 今日 | 总数 | 方式 |", "|---|---|---|---|"]
    for r in sorted(results, key=lambda x: -len([i for i in x["items"] if i["date"] == date])):
        t = len([i for i in r["items"] if i["date"] == date])
        L.append(f'| {r["site"]["name"]} | {t} | {len(r["items"])} | {r["site"]["mode"]} |')

    L += ["", "## 附注：已排除平台", ""]
    for k, v in BLOCKED.items():
        L.append(f"- **#{k}** {v}")

    md = "\n".join(L)
    path = os.path.join(outdir, f"招投标日报_{date}.md")
    open(path, "w", encoding="utf-8").write(md)
    print(f"\n日报已生成：{path}")
    print(f"今日 {len(today_items)} 条 → 保留 {len(keep_t)} / 待定 {len(pend_t)} "
          f"/ 剔除 {len(_today(pools['reject']))}")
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
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--rules", action="store_true", help="打印筛选规则词表规模后退出")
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
        print(f"可抓站点 {len(SITES)} 家：")
        for s in SITES:
            print(f'  [{s["id"]:>2}] {s["name"]:<24} {s["mode"]:<7} {s["cat"]}')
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
                title=it["title"], date=it.get("date", ""),
                url=it.get("url", ""), train=it.get("train", False)))
        results = list(by_site.values())
        print(f"缓存重放：{len(results)} 家 / {len(cache.get('items', []))} 条\n")
        write_report(a.date, results, extra, a.out, a.days, mode=mode, extra_kws=extra)
        return

    todo = SITES
    if a.sites:
        want = {int(x) for x in a.sites.split(",") if x.strip()}
        todo = [s for s in SITES if s["id"] in want]
    if a.static_only:
        todo = [s for s in todo if s["mode"] == "static"]
    if a.render_only:
        todo = [s for s in todo if s["mode"] == "render"]

    print(f"日期 {a.date} | 口径 {'业务规则' if mode == 'train' else '关键词 ' + ','.join(extra)} "
          f"| 站点 {len(todo)} 家\n")
    st = [s for s in todo if s["mode"] == "static"]
    rd = [s for s in todo if s["mode"] == "render"]

    results = []
    if st:
        print("— 静态采集 —")
        results += crawl_static(st)
    if rd:
        print("— 浏览器渲染采集 —")
        try:
            results += crawl_render(rd, a.date, headless=not a.headed)
        except ImportError:
            print("!! 未安装 playwright，跳过渲染站。执行：pip install playwright")
    write_report(a.date, results, extra, a.out, a.days, mode=mode, extra_kws=extra)

if __name__ == "__main__":
    main()
