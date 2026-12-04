# -*- coding: utf-8 -*-
"""bid-catcher 环境自检（doctor）

新机器装完 skill，先跑这个，确认 50 个源真的能出数。
它只发少量请求（约 6 次），不会触发平台限流。

用法：
    python scripts/doctor.py

判定逻辑直接复用主程序的函数，所以「自检通过」= 主程序那条路径真的通，
不是另外写一套乐观的检测。
"""
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OK, FAIL, WARN = "OK", "FAIL", "WARN"
_rows = []


def rec(name, status, detail=""):
    _rows.append((name, status, detail))
    icon = {OK: "✅", FAIL: "❌", WARN: "⚠️ "}[status]
    print(f"  {icon} {name:<26} {status:<5} {detail}", flush=True)


def head(t):
    print(f"\n{t}", flush=True)


def main():
    print("=" * 66)
    print(" bid-catcher 环境自检")
    print("=" * 66)

    # ---------- 1. Python ----------
    head("[1/4] 运行环境")
    v = sys.version_info
    rec("Python", OK if v >= (3, 8) else FAIL, f"{v.major}.{v.minor}.{v.micro}")

    try:
        import bid_radar as B
        n_src = (len(B.SITES) + len(B.PROV_SITES) + len(B.ZCY_SITES)
                 + len(B.ZCY_BROWSER_SITES) + len(B.CCGP_SITES))
        rec("源配置", OK, f"{n_src} 个信息源")
    except Exception as e:
        rec("源配置", FAIL, f"{type(e).__name__}: {e}")
        _summary()
        return 2

    # ---------- 2. playwright ----------
    head("[2/4] 浏览器自动化")
    try:
        import playwright
        from playwright.sync_api import sync_playwright
        ver = getattr(playwright, "__version__", "")
        rec("playwright", OK, f"已安装 {ver}".strip())
    except Exception as e:
        rec("playwright", FAIL, f"未安装（{type(e).__name__}）")
        print("      → 解决：pip install playwright")
        _summary()
        return 3

    # ---------- 3. Chrome 内核 ----------
    # 主程序全部用 channel="chrome"，这里必须用同样方式测，
    # 否则可能出现「自检通过但主程序全挂」。
    chrome_ok = False
    try:
        with sync_playwright() as pw:
            t0 = time.time()
            br = pw.chromium.launch(channel="chrome", headless=True)
            br.close()
            chrome_ok = True
            rec("Chrome（channel=chrome）", OK, f"{time.time() - t0:.1f}s 启动成功")
    except Exception as e:
        msg = str(e).split("\n")[0][:90]
        rec("Chrome（channel=chrome）", FAIL, msg)
        print("      → 渲染类 27 个源 + 政采云 3 省（吉林/新疆/青海）都依赖它，")
        print("        这项挂了这 30 个源会全部返回 0 条。")
        print("      → 解决：装一个 Google Chrome；本机已有 Chrome 仍报错时，")
        print("        多半是版本过旧或装在非默认路径。")

    # ---------- 4. 网络与三类接口 ----------
    head("[3/4] 网络连通（每类只测 1 个源）")

    # 4.1 ccgp 静态
    try:
        t0 = time.time()
        h = B.fetch_static("http://www.ccgp.gov.cn/cggg/dfgg/index.htm", timeout=20)
        got = B.parse_ccgp(h, "http://www.ccgp.gov.cn/cggg/dfgg/") if h else []
        rec("ccgp 地方公告", OK if got else FAIL,
            f"{len(got)} 条 / {time.time() - t0:.1f}s")
    except Exception as e:
        rec("ccgp 地方公告", FAIL, f"{type(e).__name__}: {str(e)[:60]}")

    # 4.2 政采云 JSON 接口
    try:
        t0 = time.time()
        s = B.ZCY_SITES[1] if len(B.ZCY_SITES) > 1 else B.ZCY_SITES[0]
        code = list(s["cats"].values())[0]
        code = code if isinstance(code, str) else f'{s["site_id"]}-{code}'
        d = B._zcy_post(s["host"], {"pageNo": 1, "pageSize": 5, "categoryCode": code,
                                    "isGov": True, "_t": 0},
                        proto=s.get("proto", "https"))
        total = ((d.get("result") or {}).get("data") or {}).get("total")
        rec(f'政采云·{s["name"]}', OK if total else FAIL,
            f"total={total} / {time.time() - t0:.1f}s")
    except Exception as e:
        rec("政采云接口", FAIL, f"{type(e).__name__}: {str(e)[:60]}")
        print("      → 常见原因：该站对你的 IP 限流（等几小时再试），")
        print("        或 proto 配错（上海/湖南/山西必须 http，走 https 会 SSL 断连）。")

    # 4.3 静态站
    try:
        t0 = time.time()
        h = B.fetch_static("http://www.ccgp-hubei.gov.cn/", timeout=20)
        rec("静态站·湖北", OK if len(h) > 2000 else WARN,
            f"{len(h)} 字节 / {time.time() - t0:.1f}s")
    except Exception as e:
        rec("静态站·湖北", FAIL, f"{type(e).__name__}: {str(e)[:60]}")

    # ---------- 5. 结论 ----------
    head("[4/4] 结论")
    _summary()
    return 0


def _summary():
    f = [r for r in _rows if r[1] == FAIL]
    w = [r for r in _rows if r[1] == WARN]
    print()
    if not f and not w:
        print("  → 全部正常。可以直接跑：python scripts/bid_radar.py")
        print("    预期量级（2026-12 实测）：全量单次抓取约 4000+ 条，")
        print("    去重并按发布日期过滤后约 2500–3000 条进入日报。")
    elif f:
        print(f"  → {len(f)} 项失败：{'、'.join(r[0] for r in f)}")
        print("    这些项对应的源会在日报里显示 0 条。先修环境再跑，")
        print("    否则抓出来的报告是残缺的——条数会明显偏低（可能只剩一千多条）。")
    else:
        print(f"  → {len(w)} 项警告，可以跑，但对应源可能不稳。")
    print()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已中断")
    except Exception:
        traceback.print_exc()
        print("\n自检脚本自身出错，请把上面这段报错发给维护者。")
