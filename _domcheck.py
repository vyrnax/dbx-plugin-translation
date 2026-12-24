# -*- coding: utf-8 -*-
"""前端静态闸门：DOM 悬空引用 / 关键元素 / 重复函数声明。

与 _buildpkg.js 内建的自检同规则，方便单独快速跑（不需要先编译侧车）。

规则来源（都是 dbx-todo 记录过的真实事故）：

  1) app.js 里出现 `$("x").` —— 对 getElementById 结果直接取属性。
     x 不存在时是 `Cannot set properties of null`，而它通常位于绑定/boot
     开头，会把整个界面连坐搞死（历史事故：所有按钮失效 + 数据从不落盘）。
     本项目已改用 val(id)/setVal(id,v) 与 click()/on() 安全绑定，但仍要守住。

  2) `click("x", fn)` / `on("x", ev, fn)` 是安全绑定；缺失元素只告警不致命。

  3) index.html 里被注释掉的 id 会被单独列出（最容易被漏掉的一类）。

  4) 同名函数声明会被后声明的覆盖，先声明的那个静默失效 —— 必须静态兜住。
     历史事故：confirmModal 定义两次 → 删除按钮里传字符串进去
     → `lines.join is not a function` 抛错。

  5) 关键元素清单（CRITICAL）必须都在 index.html 真实存在。

  6) 功能开关必须与 HTML 一致：开关 true 就得有元素，false 就不能有。
"""
import io
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(BASE, "ui")

def read(name):
    with io.open(os.path.join(UI, name), encoding="utf-8") as f:
        return f.read()

html = read("index.html")
app = read("app.js")
storage = read("storage.js")
engines = read("engines.js")
history = read("history.js")

html_live = re.sub(r"<!--.*?-->", "", html, flags=re.S)
live_ids = set(re.findall(r'\bid="([^"]+)"', html_live))
commented_ids = sorted(set(re.findall(r'\bid="([^"]+)"', html)) - live_ids)

fails = []
warns = []

print("HTML 可用 id (%d)" % len(live_ids))
if commented_ids:
    print("被注释掉的 id: %s" % ", ".join(commented_ids))
print()

# ---------- ① 悬空属性访问 ----------
# 扫描前去掉注释：注释里会引用历史错误代码，不能当真
def strip_js(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"^[ \t]*//.*$", "", src, flags=re.M)
    return src

for fname, src in (("app.js", app), ("engines.js", engines),
                   ("history.js", history), ("storage.js", storage)):
    code = strip_js(src)
    for m in re.finditer(r'\$\("([^"]+)"\)\s*\.', code):
        rid = m.group(1)
        if rid not in live_ids:
            line = code[:m.start()].count("\n") + 1
            fails.append('%s 第 %d 行：对不存在的 #%s 直接取属性（会抛 TypeError 并连坐启动）'
                         % (fname, line, rid))

if fails:
    print("!! 不安全引用（必须修）:")
    for f in fails:
        print("   - " + f)
else:
    print("OK：没有对缺失元素取属性的代码。")

# ---------- ② 同名函数声明覆盖 ----------
dupes_all = []
for fname, src in (("app.js", app), ("engines.js", engines),
                   ("history.js", history), ("storage.js", storage)):
    code = strip_js(src)
    sigs = {}
    # 匹配 2 空格缩进的顶层函数声明（IIFE 内的模块级函数）
    for m in re.finditer(r'^  function (\w+)\s*\(', code, flags=re.M):
        sigs.setdefault(m.group(1), []).append(code[:m.start()].count("\n") + 1)
    for name, lines in sigs.items():
        if len(lines) > 1:
            dupes_all.append("%s: %s 定义于第 %s 行" % (fname, name, ", ".join(str(x) for x in lines)))

if dupes_all:
    print("!! 重复的函数声明（后者会覆盖前者，必须改名）:")
    for d in dupes_all:
        print("   - " + d)
else:
    print("OK：没有重复的函数声明。")

# ---------- ③ 关键元素清单 ----------
CRITICAL = [
    # 骨架
    "app", "topbar", "main", "statusbar", "toast",
    # 视图切换
    "btn-view-translate", "btn-view-engines", "btn-view-history", "btn-view-settings",
    "view-translate", "view-engines", "view-history", "view-settings",
    # 翻译页
    "sel-source-lang", "sel-target-lang", "sel-engine", "btn-swap",
    "src-text", "src-count", "dst-text", "dst-wrap", "dst-count", "dst-empty",
    "dst-cursor", "btn-translate", "btn-cancel", "btn-copy-dst", "btn-clear-src",
    "btn-clear-dst", "btn-paste", "chk-instant", "chk-stream",
    "translate-hint", "translate-meta", "no-engine", "btn-add-first-engine",
    # 引擎页
    "engine-list", "engine-empty", "btn-add-engine",
    # 引擎弹框
    "engine-modal", "engine-modal-title", "engine-kind", "engine-kind-desc",
    "engine-name", "engine-name-hint",
    "engine-fields", "engine-form-error", "btn-engine-save", "btn-engine-test",
    "btn-engine-cancel", "btn-engine-delete", "btn-close-engine-modal",
    # 历史页
    "history-list", "history-empty", "history-search", "history-chips",
    "history-count", "history-pager", "btn-history-prev", "btn-history-next",
    "btn-clear-history",
    # 设置页
    "set-instant-enabled", "set-instant-debounce", "set-instant-minchars",
    "set-instant-maxlength", "set-stream-enabled", "set-chunk-delay",
    "set-history-limit", "set-default-source", "set-default-target",
    "btn-save-settings", "settings-status",
    # 外观只读展示（跟随宿主，无手动覆盖控件）
    "info-theme", "info-locale", "info-font", "info-token-count",
    "info-datadir", "info-dbpath", "info-version", "info-secret",
    "btn-reconnect", "btn-settings-export", "btn-settings-import", "btn-settings-diag",
    # 警示条
    "banner-not-persistent", "banner-not-persistent-text", "btn-banner-retry",
    "banner-insecure-secret", "banner-insecure-secret-text",
    # 弹框与菜单
    "more-menu", "btn-more", "btn-export", "btn-import", "btn-diag", "btn-swap-lang",
    "confirm-modal", "confirm-title", "confirm-lines", "btn-confirm-yes", "btn-confirm-no",
    "diag-modal", "diag-content", "btn-diag-copy", "btn-close-diag",
    "file-input", "engine-badge", "status-dot", "status-text", "status-version",
]
missing = [c for c in CRITICAL if c not in live_ids]
if missing:
    print("!! index.html 缺关键元素 (%d): %s" % (len(missing), ", ".join(missing)))
else:
    print("OK：关键元素齐备（%d 项）。" % len(CRITICAL))

# ---------- ④ 功能开关与 HTML 一致 ----------
app_code = strip_js(app)
m = re.search(r'var\s+SHOW_DIAG_BAR\s*=\s*(true|false)', app_code)
if not m:
    print("!! app.js 缺少 SHOW_DIAG_BAR 开关（置顶诊断条的状态无法自证）")
elif m.group(1) == "true" and "diag-bar" not in live_ids:
    print("!! SHOW_DIAG_BAR=true 但 index.html 里 #diag-bar 不存在")
elif m.group(1) == "false" and "diag-bar" in live_ids:
    print("!! SHOW_DIAG_BAR=false 但 index.html 里 #diag-bar 仍存在（上线不该出现）")
else:
    print("OK：SHOW_DIAG_BAR=%s 与 HTML 一致。" % m.group(1))

m2 = re.search(r'var\s+ENABLE_IMPORT\s*=\s*(true|false)', app_code)
if not m2:
    print("!! app.js 缺少 ENABLE_IMPORT 开关")
else:
    has_btn = "btn-import" in live_ids and "file-input" in live_ids
    if m2.group(1) == "true" and not has_btn:
        print("!! ENABLE_IMPORT=true 但 #btn-import / #file-input 缺失")
    elif m2.group(1) == "false" and has_btn:
        print("!! ENABLE_IMPORT=false 但导入入口仍在 HTML 里")
    else:
        print("OK：ENABLE_IMPORT=%s 与 HTML 一致。" % m2.group(1))

# ---------- ⑤ 安全约束 ----------
# 译文与用户输入绝不能用 innerHTML（上游返回内容是不可信数据）
for fname, src in (("app.js", app), ("engines.js", engines),
                   ("history.js", history), ("storage.js", storage)):
    code = strip_js(src)
    for m in re.finditer(r'\.innerHTML\s*=', code):
        line = code[:m.start()].count("\n") + 1
        print("!! %s 第 %d 行使用了 innerHTML 赋值（XSS 风险，改用 textContent）" % (fname, line))

# localStorage 在 opaque origin 沙箱里会抛 SecurityError
for fname, src in (("app.js", app), ("engines.js", engines),
                   ("history.js", history), ("storage.js", storage)):
    code = strip_js(src)
    if re.search(r'\blocalStorage\b|\bsessionStorage\b', code):
        print("!! %s 引用了 localStorage/sessionStorage（沙箱里会抛 SecurityError）" % fname)

# 桥接用法：API 永远是 window.dbxPlugin 本身，不能把 ready 的结果当 API
if re.search(r'dbxPlugin\.ready\.then\(\s*boot\s*\)', app_code):
    print("!! app.js 用 dbxPlugin.ready 卡住启动（宿主不发 init 时会永远空白）")
if "window.dbxPlugin" not in storage:
    print("!! storage.js 未以 window.dbxPlugin 为 API 对象")
if 'invoke(method' not in storage and "api.invoke(" not in storage:
    print("!! storage.js 未使用 invoke(method, params, {timeoutMs}) 形态")

print("OK：安全约束检查完成。")

# ---------- ⑥ i18n 键覆盖 ----------
# 历史坑：info-secret 的「（系统密钥库，真加密）」被硬编码成中文，
# 切到英文界面仍然显示中文；另一类是键名写错，界面直接显示 "identifierSplit"。
# 这两种都【只在特定语言下暴露】，中文环境里永远测不出来，所以固化成静态闸门：
#   a) index.html 里 data-i18n / data-i18n-placeholder 引用的键，两份字典都得有
#   b) JS 里 t("字面键") 引用的键，两份字典都得有
i18n_raw = strip_js(read("i18n.js"))


def locale_keys(tag):
    """取某个 locale 块顶层的键集合（按大括号配对截取块内容）。"""
    m = re.search(r'["\']?%s["\']?\s*:\s*\{' % re.escape(tag), i18n_raw)
    if not m:
        return None
    i, depth = m.end(), 1
    while i < len(i18n_raw) and depth > 0:
        if i18n_raw[i] == "{":
            depth += 1
        elif i18n_raw[i] == "}":
            depth -= 1
        i += 1
    block = i18n_raw[m.end():i - 1]
    # 字典项是 6 空格缩进的 `key:`；嵌套块（contributions 等）缩进更深，不会误收
    return set(re.findall(r"^\s{6}([A-Za-z0-9_]+)\s*:", block, re.M))


need = set(re.findall(r'data-i18n(?:-placeholder)?="([^"]+)"', html_live))
for src in (app, engines, history):
    need |= set(re.findall(r'\bt\(\s*"([A-Za-z0-9_]+)"', strip_js(src)))

i18n_bad = []
for tag in ("zh-CN", "en"):
    kv = locale_keys(tag)
    if kv is None:
        i18n_bad.append("i18n.js 里找不到 %s 语言块" % tag)
        continue
    miss = sorted(need - kv)
    if miss:
        i18n_bad.append("%s 缺 %d 个键: %s" % (tag, len(miss), ", ".join(miss[:12])))

if i18n_bad:
    for msg in i18n_bad:
        print("!! i18n 键覆盖：%s" % msg)
else:
    print("OK：i18n 键覆盖完整（HTML + t() 引用的 %d 个键在 zh-CN/en 两份字典里都有）。" % len(need))

# ---------- ⑦ 首帧主题跟随 ----------
# 历史事故（用户连续两轮反馈）：深色宿主下第一次打开插件是白屏/浅色，
# 约 430ms 后才变深色。根因有两条，都必须静态兜住：
#
#   a) styles.css 的 :root 全是硬编码浅色，var(--color-*) 出现 0 次 ——
#      宿主随 init 注入的 --color-* token 根本没有被消费，
#      配色只能等 JS 的 applyTheme() 搬运，而它排在 S.init() 链尾。
#      对照：dbx-plugin-cronpulse 的 :root 写成 var(--color-background, #fff)，
#      宿主注入即生效，所以它没有首帧问题。
#   b) applyTheme() 在宿主确认前按兜底 appearance=light 无条件写
#      body[data-theme] 与 color-scheme，把深色宿主钉成浅色。
#
# 这两条在浅色主题下【完全看不出】，切主题也正常，只有深色首帧才暴露，
# 所以固化成闸门而不是靠人眼回归。
css = read("styles.css")
root_block = re.search(r":root\s*\{(.*?)\n\}", css, re.S)
theme_bad = []
if not root_block:
    theme_bad.append("styles.css 找不到 :root 块")
else:
    body_root = root_block.group(1)
    if "var(--color-" not in body_root:
        theme_bad.append(
            ":root 里没有 var(--color-*) —— 宿主随 init 注入的 token 不会被消费，"
            "首帧必然停在硬编码浅色（白屏根因 a）")
    if "var(--font-sans" not in body_root:
        theme_bad.append(":root 的字体没有走 var(--font-sans, 兜底)")
    if re.search(r"color-scheme\s*:\s*light\s*;", body_root):
        theme_bad.append(
            ":root 把 color-scheme 钉死成 light —— 深色宿主的原生控件首帧会是浅色（白屏根因 b）")
    # 核心颜色变量必须真的引用宿主 token，而不是只在注释里提一句
    for var_name in ("--bg", "--panel", "--text", "--border", "--primary"):
        m = re.search(r"(^|\n)\s*%s\s*:[^;]*;" % re.escape(var_name), body_root)
        if m and "var(--color-" not in m.group(0):
            theme_bad.append(":root 的 %s 未引用宿主 --color-* token" % var_name)

# applyTheme 不得在拿到可信依据前无条件写外观标记
app_fn = re.search(r"function applyTheme\s*\([^)]*\)\s*\{(.*?)\n  \}", app_code, re.S)
if not app_fn:
    theme_bad.append("app.js 找不到 applyTheme 函数")
else:
    fn = app_fn.group(1)
    if re.search(r"document\.body\.dataset\.theme\s*=", fn):
        theme_bad.append(
            "applyTheme 直接写 document.body.dataset.theme —— "
            "应改为只在实测出亮度/宿主已确认时经 markAppearance 写入（白屏根因 b）")
    if "isEnvConfirmed" not in fn and "toneOf" not in fn:
        theme_bad.append(
            "applyTheme 既没实测亮度(toneOf)也没判断宿主是否已确认(isEnvConfirmed)，"
            "会把兜底 light 当成宿主真值")

# storage.js 读主题必须走 bridge()，不能只读模块内 api ——
# api 要等 S.init() 的 waitBridge 才赋值，boot() 第一步读它必然拿到 null，
# 于是「宿主 init 早到了、我们却说自己没主题」。这是本项目最隐蔽的一条根因。
if "function bridge(" not in storage:
    theme_bad.append("storage.js 缺少 bridge()：读宿主桥接必须优先 window.dbxPlugin")
else:
    rt = re.search(r"function readThemeObject\s*\([^)]*\)\s*\{(.*?)\n  \}", storage, re.S)
    if not rt:
        theme_bad.append("storage.js 找不到 readThemeObject")
    elif "bridge()" not in rt.group(1):
        theme_bad.append(
            "readThemeObject 仍在读模块内 api 而非 bridge() —— "
            "boot() 首帧会拿到 null 而误判宿主无主题（白屏根因 c）")

if theme_bad:
    for msg in theme_bad:
        print("!! 首帧主题跟随：%s" % msg)
    fails.append("theme")
else:
    print("OK：首帧主题跟随（:root 消费宿主 token、applyTheme 不钉死 light、"
          "readThemeObject 走 bridge()）。")

# ---------- 汇总 ----------
print()
if fails or dupes_all or missing or i18n_bad:
    print("RESULT: FAIL")
    sys.exit(1)
print("RESULT: PASS")
