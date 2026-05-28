import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import re
import time
from datetime import datetime
from urllib.parse import urljoin

app = Flask(__name__)
CORS(app)

# ============================================================
# 数据源配置 — 山东省考报名相关官方网站
# ============================================================
SOURCES = [
    {
        "name": "灯塔-党建在线（录用公务员）",
        "url": "https://www.dtdjzx.gov.cn/lygwy/index.jhtml",
        "type": "省考公告",
    },
    {
        "name": "山东人事考试信息网",
        "url": "http://hrss.shandong.gov.cn/rsks/articles/ch03437/index.html",
        "type": "考试通知",
    },
    {
        "name": "山东省人力资源和社会保障厅（公务员招考）",
        "url": "http://hrss.shandong.gov.cn/channels/ch00031/",
        "type": "招考信息",
    },
    {
        "name": "山东人事考试信息网（公务员招考）",
        "url": "http://hrss.shandong.gov.cn/rsks/articles/ch03433/index.html",
        "type": "公务员招考",
    },
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
}

# ============================================================
# 关键词匹配
# ============================================================
KEYWORDS = [
    "公务员", "省考", "报名", "招考", "招录", "考试公告",
    "笔试", "面试", "职位表", "准考证", "成绩查询",
    "资格审查", "录用公示", "递补", "调剂", "选调生",
    "山东省考", "公务员考试", "行政职业能力测验", "申论",
]


def matches_keywords(text):
    """检查文本是否匹配考试相关关键词"""
    if not text:
        return False
    text_lower = text.lower()
    for kw in KEYWORDS:
        if kw in text_lower:
            return True
    return False


def extract_date(text):
    """从文本中提取日期"""
    patterns = [
        r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})[日]?",
        r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 2020 <= y <= 2030 and 1 <= mo <= 12 and 1 <= d <= 31:
                return f"{y}-{mo:02d}-{d:02d}"
    return ""


def fetch_source(source):
    """抓取单个数据源"""
    results = []
    try:
        resp = requests.get(source["url"], headers=HEADERS, timeout=15)
        resp.encoding = resp.apparent_encoding or "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")

        # 查找所有链接
        for a_tag in soup.find_all("a", href=True):
            title = a_tag.get_text(strip=True)
            href = a_tag["href"]
            if not title or len(title) < 4:
                continue

            # 过滤无关链接
            if not matches_keywords(title):
                continue

            full_url = urljoin(source["url"], href)
            date_str = extract_date(title)
            if not date_str:
                # 尝试从父元素找日期
                parent = a_tag.parent
                parent_text = parent.get_text(strip=True) if parent else ""
                date_str = extract_date(parent_text)

            results.append({
                "title": title,
                "url": full_url,
                "date": date_str or "未知",
                "source": source["name"],
                "type": source["type"],
            })

    except requests.RequestException as e:
        print(f"[ERROR] 抓取 {source['name']} 失败: {e}")
        results.append({
            "title": f"[抓取失败] {source['name']} — 请手动访问官网",
            "url": source["url"],
            "date": datetime.now().strftime("%Y-%m-%d"),
            "source": source["name"],
            "type": source["type"],
            "error": True,
        })

    return results


# ============================================================
# 路由
# ============================================================
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/search")
def api_search():
    """搜索接口 — 实时抓取各官方来源"""
    keyword = request.args.get("keyword", "").strip()
    start = time.time()

    all_results = []
    for source in SOURCES:
        results = fetch_source(source)
        all_results.extend(results)

    # 关键词过滤
    if keyword:
        all_results = [
            r for r in all_results
            if keyword in r["title"] or keyword in r["source"] or keyword in r["type"]
        ]

    # 按日期排序（未知排最后）
    def sort_key(item):
        d = item.get("date", "未知")
        if d == "未知":
            return "0000-00-00"
        return d

    all_results.sort(key=sort_key, reverse=True)

    elapsed = round(time.time() - start, 2)
    return jsonify({
        "success": True,
        "count": len(all_results),
        "elapsed": elapsed,
        "keyword": keyword or None,
        "results": all_results,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })


@app.route("/api/links")
def api_links():
    """快捷链接 — 直接返回官网入口"""
    return jsonify({
        "official_links": [
            {
                "name": "灯塔-党建在线（公务员录用专题）",
                "url": "https://www.dtdjzx.gov.cn/lygwy/index.jhtml",
                "desc": "山东省考官方公告、报名入口、职位表下载",
            },
            {
                "name": "山东人事考试信息网",
                "url": "http://hrss.shandong.gov.cn/rsks/",
                "desc": "报名系统、准考证打印、成绩查询",
            },
            {
                "name": "山东省人社厅（公务员招考）",
                "url": "http://hrss.shandong.gov.cn/channels/ch00031/",
                "desc": "招考简章、政策文件",
            },
            {
                "name": "2026年度山东省考报名入口",
                "url": "http://hrss.shandong.gov.cn/rsks/ksbm/",
                "desc": "考试报名系统（通常在公告发布后开放）",
            },
        ]
    })


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
