# v0.2.6

> 插件 ID：`com.vyrnax.translation` ｜ 最低 DBX 版本：`0.6.21` ｜ 权限：`host.events`
>
> 本版是**问题修复版**，解决升级 DBX 后暴露的两个问题：数据存不上、首次打开白屏一下。
> 功能无新增，无需重新配置引擎。

## 修复

- **升级 DBX 后提示「数据存储不可用：无法打开 translation.db」**
  新版宿主在 Windows 注入的 `DBX_PLUGIN_DATA_DIR` 变成 `\\?\C:\...` 这种
  Win32 命名空间（verbatim）路径。普通文件 API 能用（所以日志写得出来、看起来一切正常），
  但 SQLite 驱动打不开它，还回了个误导性的 `out of memory (14)`（实为 SQLITE_CANTOPEN），
  于是提示语把人往「权限不够」上带。现在侧车在解析数据目录时统一剥掉
  `\\?\` / `\\.\` 前缀（`\\?\UNC\` 还原成 `\\server\share`），
  并在日志里同时记录宿主给的原始值与实际采用的值，便于复核。
  **已有数据不会丢**：那只是打不开，不是被清空。
- **首次打开插件会先白屏（浅色）约 0.4 秒，再跳到深色**
  根因有三条，已全部修掉：
  1. `styles.css` 的 `:root` 原本全是硬编码浅色，`var(--color-*)` 出现 0 次 ——
     宿主随 `init` 注入的 `--color-*` token 根本没被消费，配色只能等 JS 搬运；
  2. JS 读主题走的是模块内变量 `api`，而它要等 `S.init()` 才赋值，
     于是 `boot()` 首帧必然读到空值，把界面按兜底 `light` 钉死；
  3. 纠正动作排在 `S.init()` 链尾，而链上有个实测 427ms 的侧车 `ping`。
     现在 `:root` 改成「宿主 token 优先 + 现值兜底」，首帧无需 JS 即跟随；
     `applyTheme()` 改为按【实测底色亮度】决定外观，宿主确认前不再擅自写 `light`；
     主题读取优先用 `window.dbxPlugin`，不再等整条初始化链跑完。
- **首次打开界面会闪一下英文再变回中文**
  与白屏同源：宿主 `init` 到达前 `dbxPlugin.locale` 是桥接闭包的初始值，
  拿它刷新就把静态中文刷成英文。现在宿主未确认前保持中文不动。
- **圆角与弱底色不跟随宿主**
  `--radius` 现在消费宿主的 `--radius-md`；`--primary-weak` / `--danger-weak` /
  `--warn-weak` / `--ok-weak` / `--text-3` / `--primary-hover` 改由 `color-mix`
  从最终生效的底色与主色派生，深浅两套主题自动协调，不再出现
  「宿主是深色但提示条底色仍是浅色」。不支持 `color-mix` 的老浏览器沿用兜底值。

## 验证

用无头 Edge 做「修复前 / 修复后」对照，模拟宿主深色 `init` 且侧车 `ping` 慢 400ms：

| 场景 | 修复前 body 背景 | 修复后 body 背景 |
|---|---|---|
| 深色宿主（带 token） | `rgb(246,247,249)` 浅 | `rgb(22,24,29)` 深 |
| 浅色宿主（带 token） | `rgb(246,247,249)` 兜底 | `rgb(255,255,255)` 跟随宿主 |
| 老宿主（只有 appearance，无 token） | `rgb(246,247,249)` 浅 | `rgb(22,24,29)` 深 |
| 桥接完全不存在 | `rgb(246,247,249)` 浅 | `rgb(246,247,249)` 浅（正确兜底） |

并给 `_domcheck.py` 加了第 ⑦ 节静态闸门，把上述三条根因固化：
`:root` 必须消费 `--color-*`、`color-scheme` 不得钉死 `light`、
`applyTheme` 不得无条件写 `body[data-theme]`、`readThemeObject` 必须走 `bridge()`。
已做变异验证：四处分别改坏，闸门均正确报红。

其余回归：`go test ./...` 全绿、`node _e2e.mjs` 152 通过 / 0 失败、
`python _domcheck.py` PASS、`gofmt` / `go vet` 干净。
