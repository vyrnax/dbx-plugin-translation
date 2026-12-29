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

# ---------- ⑧ 下拉/菜单悬停高亮统一 ----------
# 历史事故（用户反馈）：「任何下拉框鼠标扫过选项都应该有高亮，现在完全没反应」。
# 根因：菜单项 :hover 用了 --panel-2（次级面板底色），深色主题下与 --panel
# 只差 7/255 亮度，肉眼分辨不出；浅色下同样很弱。
# 现在统一由 --menu-hover / --menu-press 两个专用语义变量驱动
# （由前景色按 9%/16% 混入面板色派生，深浅两个主题都有足够对比度）。
#
# 闸门按【选择器语义】扫而不是只认两个类名 ——
# 要防的是「以后新增一个下拉框又写回 --panel-2 / 又用小手光标」。
menu_bad = []
css_rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
# 先去掉注释，避免注释里提到的类名被当成规则
css_nocomment = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
menu_sel = re.compile(r"(menu-item|kind-item|menu-opt|dropdown-item)", re.I)
MENU_KEYS = ("--menu-hover", "--menu-press")
for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css_nocomment):
    s = sel.strip()
    if not menu_sel.search(s):
        continue
    # 光标：菜单项按原生惯例是【箭头】，不是小手。
    # 必须扫基础规则（cursor 写在 .kind-item / .menu-item 本体上，
    # 不在 :hover 里）—— 只扫 :hover 会漏掉「把基础规则改回 pointer」这种回归。
    if ":hover" not in s and ":active" not in s and ":focus" not in s:
        if re.search(r"cursor\s*:\s*pointer", body):
            menu_bad.append(
                "%s 用了 cursor:pointer —— 菜单/下拉项按原生惯例应为箭头 default" % s)
    if ":hover" in s:
        if "--panel-2" in body or "--panel-3" in body:
            menu_bad.append(
                "%s 的 :hover 用了 --panel-2/-3（与 --panel 亮度差仅 7/255，"
                "深色下看不出高亮）—— 应改用 var(--menu-hover)" % s)
        # 接受 --menu-hover 或 --menu-press：
        # 已选中项被悬停时【有意】用更实的 press 底色，
        # 否则与 is-active 的主色弱底区分不出鼠标在哪一项。
        if "--menu-hover" not in body and "--menu-press" not in body:
            menu_bad.append(
                "%s 的 :hover 没用 var(--menu-hover/--menu-press)，高亮色不统一" % s)

# 语义变量必须定义齐（浅色 :root + 深色块两处兜底）
for k in MENU_KEYS:
    if css.count(k + ":") < 2:
        menu_bad.append("styles.css 里 %s 定义不足（应至少有浅色/深色两处兜底）" % k)
# 派生定义必须存在：只靠两处硬编码兜底，宿主换任意调色板时高亮就不跟手了
if not re.search(r"--menu-hover\s*:\s*color-mix\(", css):
    menu_bad.append(
        "--menu-hover 缺少 color-mix 派生定义 —— 高亮不会跟随宿主调色板")
if "@supports (color: color-mix" not in css:
    menu_bad.append("styles.css 缺少 color-mix 的 @supports 块")

if menu_bad:
    for msg in menu_bad:
        print("!! 下拉高亮统一：%s" % msg)
    fails.append("menu")
else:
    print("OK：下拉/菜单悬停高亮统一（--menu-hover/--menu-press，光标为箭头）。")

# ---------- ⑨ 必填校验不得重复提示 ----------
# 历史事故（用户反馈）：字段上已经就地标红并写了「『xxx』为必填项」，
# 底部又汇总了一遍「还有 N 个必填项未填写，已在下方标红」——
# 既是重复提示，方位词还是反的（汇总条在最底部，字段在它【上面】）。
# 现在校验反馈只存在于字段本身，底部条只留给侧车真实错误与兜底情况。
valid_bad = []
eng_code = strip_js(engines)
rv = re.search(r"function reportValidation\s*\([^)]*\)\s*\{(.*?)\n  \}", eng_code, re.S)
if not rv:
    valid_bad.append("engines.js 找不到 reportValidation 函数")
else:
    body = rv.group(1)
    # 「有具体字段」的分支：从 if (v && v.wrap) 到下一个顶层 else 之前
    branch = re.search(r"if\s*\(v && v\.wrap\)\s*\{(.*?)(?:\n    \}|\n  \})", body, re.S)
    if not branch:
        valid_bad.append("reportValidation 里找不到 v.wrap 分支（结构变了，需人工确认）")
    elif "showFormError" in branch.group(1):
        valid_bad.append(
            "reportValidation 的字段分支又写了 showFormError —— "
            "字段已就地提示，底部再汇总属重复提示（且方位词容易写反）")

# 方位事实：汇总条必须排在字段容器之后（即视觉上在【下面】）
pos_fields = html_live.find('id="engine-fields"')
pos_err = html_live.find('id="engine-form-error"')
if pos_fields < 0 or pos_err < 0:
    valid_bad.append("index.html 找不到 #engine-fields 或 #engine-form-error")
elif pos_fields > pos_err:
    valid_bad.append(
        "#engine-form-error 现在排在 #engine-fields 【之前】（DOM 顺序变了）——"
        "任何校验文案里的「上方/下方」都需要重新核对，别沿用旧描述")

# 校验相关文案不得出现方向词（这类词一旦写进提示就极易与真实布局不符）
for key in ("fieldRequired", "engineNameRequired"):
    for tag in ("zh-CN", "en"):
        m = re.search(r'%s\s*:\s*"([^"]*)"' % key, i18n_raw)
        if m and re.search(r"上方|下方|上面|下面|above|below", m.group(1), re.I):
            valid_bad.append("i18n 键 %s(%s) 含方位词，容易与实际布局不符: %s" % (key, tag, m.group(1)))

if valid_bad:
    for msg in valid_bad:
        print("!! 校验提示唯一性：%s" % msg)
    fails.append("validation")
else:
    print("OK：必填校验只就地提示，底部不再重复汇总（且方位事实已钉住）。")

# ---------- 汇总 ----------
print()
if fails or dupes_all or missing or i18n_bad:
    print("RESULT: FAIL")
    sys.exit(1)
print("RESULT: PASS")
