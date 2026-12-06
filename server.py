#!/usr/bin/env python3
"""选品风险研判助手 · 站点服务（静态站点 + live 真实检索 API）

职责：
    - 托管主站静态文件（index.html / live.html / materials 等）
    - /api/search、/api/quota：封装知乎官方 CLI 的只读能力，现场可验证真实调用
      凭证只存服务端（环境变量优先，回退沙箱内受限文件），前端不持有 Token

运行：
    ZHIHU_ACCESS_SECRET=<secret> python3 server.py        # 本地
    PORT=$PORT python3 server.py                          # 部署形态（监听 $PORT / 0.0.0.0）
"""
import json
import os
import subprocess

from flask import Flask, jsonify, request, send_from_directory

CLI = os.environ.get("ZHIHU_CLI", "/root/.local/share/zhihu-cli/current/zhihu-cli")
BASE = os.path.dirname(os.path.abspath(__file__))
# 凭证回退来源（沙箱内、站点目录之外，不可被 HTTP 访问）
SECRET_FILE = "/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d70-07ab7bdb7000/zhihu_secret.txt"
PORT = int(os.environ.get("PORT", 5055))

app = Flask(__name__)


def zhihu_env():
    env = dict(os.environ)
    if not env.get("ZHIHU_ACCESS_SECRET") and os.path.exists(SECRET_FILE):
        env["ZHIHU_ACCESS_SECRET"] = open(SECRET_FILE).read().strip()
    return env


def run_cli(args, timeout=90):
    env = zhihu_env()
    if not env.get("ZHIHU_ACCESS_SECRET"):
        return None, "服务端未配置 ZHIHU_ACCESS_SECRET 环境变量（凭证不进前端、不进代码库）"
    try:
        p = subprocess.run([CLI] + args, capture_output=True, text=True, timeout=timeout, env=env)
        out = (p.stdout or "").strip() or (p.stderr or "").strip()
        return json.loads(out), None
    except subprocess.TimeoutExpired:
        return None, "调用超时（%ds）" % timeout
    except json.JSONDecodeError:
        return None, "CLI 返回非 JSON：" + (out or "")[:200]


# ---------- 静态站点 ----------

@app.route("/")
def index():
    return send_from_directory(BASE, "index.html")


@app.route("/live.html")
def live_page():
    return send_from_directory(BASE, "live.html")


@app.route("/<path:filename>")
def static_files(filename):
    # 禁止越出站点目录；API 路由优先匹配，不会落到这里
    return send_from_directory(BASE, filename)


# ---------- live API ----------

DIMS = ['同质化与跟风', '合规与知识产权', '差异化可防守性', '需求线索强度',
        '差评与退货隐患', '供应链与库存', '生命周期与窗口期', '信息完整度']


def extract_json(text):
    """从大模型输出中提取第一个完整 JSON 对象（容忍 ```json 围栏与前后废话）"""
    start = text.find('{')
    end = text.rfind('}')
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


@app.route("/api/quota")
def quota():
    data, err = run_cli(["quota"])
    if err:
        return jsonify({"ok": False, "error": err})
    return jsonify({"ok": True, "data": data})


@app.route("/api/search")
def search():
    q = (request.args.get("q") or "").strip()
    scope = request.args.get("scope", "zhihu")
    try:
        count = int(request.args.get("count", 5) or 5)
    except ValueError:
        count = 5
    if not q:
        return jsonify({"ok": False, "error": "缺少 q 参数"})
    if scope not in ("zhihu", "global"):
        return jsonify({"ok": False, "error": "scope 仅支持 zhihu / global"})
    count = min(max(count, 1), 10)
    data, err = run_cli(["search", scope, "--query", q, "--count", str(count), "--timeout", "80s"])
    if err:
        return jsonify({"ok": False, "error": err})
    return jsonify({"ok": True, "data": data})


@app.route("/api/analyze", methods=["POST"])
def analyze():
    """AI 归因分析：立场分侧 + 隐含风险信号识别。

    封装知乎直答（zhihu-cli answer），服务端持有凭证，前端只收结构化结果。
    请求体：{"obj": {...}, "clues": [{title, author, type, dims, cred, voteUp, contentText}]}
    响应：{"ok": true, "data": {"stances": [{i, stance, why}], "signals": [{i, signal, dim}]}}
    stance ∈ support / caution / neutral；dim 仅允许 8 大维度，其余丢弃。
    """
    body = request.get_json(silent=True) or {}
    obj = body.get("obj") or {}
    name = (obj.get("name") or "").strip()
    clues = body.get("clues") or []
    if not name:
        return jsonify({"ok": False, "error": "缺少研判对象 obj.name"})
    if not clues:
        return jsonify({"ok": True, "data": {"stances": [], "signals": [], "note": "本批无可用线索，跳过 AI 分析"}})
    clues = clues[:12]
    lines = "\n".join(
        "[%d] 《%s》（类型:%s，作者:%s，赞:%s，已归维度:%s）%s" % (
            i, (c.get("title") or "")[:80], c.get("type") or "经验帖",
            (c.get("author") or "匿名")[:20], c.get("voteUp") or 0,
            "、".join(c.get("dims") or []) or "未归类",
            (" 摘录:" + (c.get("contentText") or "")[:100]) if c.get("contentText") else "")
        for i, c in enumerate(clues))
    prompt = (
        "你是跨境电商选品风险研判助手。请基于下列从知乎公开讨论检索到的线索（只有标题与少量摘录），完成两件事。\n\n"
        "研判对象：" + name +
        ("（类目：" + obj.get("cat", "") + "）" if obj.get("cat") else "") + "\n"
        "线索列表（编号从 0 开始）：\n" + lines + "\n\n"
        "严格只输出一个 JSON 对象，不要输出任何其他文字，格式：\n"
        '{"stances":[{"i":0,"stance":"caution","why":"一句话理由"}],'
        '"signals":[{"i":1,"quote":"原文原句片段","signal":"隐含的风险含义","dim":"差评与退货隐患","confidence":"中"}]}\n'
        "规则：\n"
        "1. stances 按立场分侧：标题含别做/劝退/避雷/踩坑/退货/投诉/下架/发霉/虚标/侵权/翻车/吐槽/差评/智商税等风险表述 → caution；"
        "含值得/推荐/适合/种草/真香/好用/入手/可以尝试等 → support；两者都不明显 → neutral。"
        "已标注「多源一致」（≥2 位作者指向同一维度）且命中风险维度的一律 caution。\n"
        "2. signals 只收录没有明说、但隐含风险的间接表述（如「退货率高」「用两个月就坏」「差评集中在卡粮」），每项必须给出："
        "quote（该表述在原文中的原句片段，必须是上述线索标题或摘录里能原样找到的文字，禁止改写或编造）、"
        "signal（该表述隐含的风险含义，一句话）、dim（下列 8 个维度之一，没有就留空数组，不要硬凑："
        "同质化与跟风、合规与知识产权、差异化可防守性、需求线索强度、差评与退货隐患、供应链与库存、生命周期与窗口期、信息完整度）、"
        "confidence（高/中/低，按表述明确程度给）。\n"
        "3. 只依据给出的标题与摘录判断，禁止编造正文内容；不确定的 stance 一律 neutral。")
    data, err = run_cli(["answer", "--query", prompt, "--timeout", "60s"], timeout=80)
    if err:
        return jsonify({"ok": False, "error": err})
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return jsonify({"ok": False, "error": "直答返回结构异常"})
    parsed = extract_json(content)
    if not parsed:
        return jsonify({"ok": False, "error": "AI 输出非 JSON，无法解析", "raw": content[:300]})
    stances, seen_i = [], set()
    for s in (parsed.get("stances") or []):
        try:
            i = int(s.get("i"))
        except (TypeError, ValueError):
            continue
        if i < 0 or i >= len(clues) or i in seen_i:
            continue
        stance = s.get("stance")
        if stance not in ("support", "caution", "neutral"):
            continue
        stances.append({"i": i, "stance": stance, "why": str(s.get("why") or "")[:80]})
        seen_i.add(i)
    signals = []
    for g in (parsed.get("signals") or []):
        try:
            i = int(g.get("i"))
        except (TypeError, ValueError):
            continue
        if i < 0 or i >= len(clues):
            continue
        dim = g.get("dim")
        if dim not in DIMS:
            continue
        quote = str(g.get("quote") or "").strip()
        signal = str(g.get("signal") or "").strip()
        confidence = g.get("confidence")
        if confidence not in ("高", "中", "低"):
            confidence = "中"
        # quote 校验：必须是线索原文（标题或摘录）的子串，防止 AI 编造引用；不过即丢
        src_text = (clues[i].get("title") or "") + " " + (clues[i].get("contentText") or "")
        norm = lambda s: "".join(str(s).split())
        if not quote or norm(quote) not in norm(src_text):
            continue
        signals.append({"i": i, "quote": quote[:60], "signal": (signal or quote)[:60],
                        "dim": dim, "confidence": confidence})
    return jsonify({"ok": True, "data": {"stances": stances, "signals": signals}})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
