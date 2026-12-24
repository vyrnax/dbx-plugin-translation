package store

import (
	"runtime"
	"strings"
)

// Windows 的命名空间前缀。
const (
	// verbatimPrefix 是「扩展长度路径」前缀（Win32 命名空间）。
	// 宿主在 Windows 上对路径做规范化时就会得到它。
	verbatimPrefix = `\\?\`
	// verbatimUNCMarker 是 verbatim 前缀 + UNC 的组合形式。
	verbatimUNCMarker = `\\?\UNC\`
	// deviceNamespacePfx 是设备命名空间前缀，对普通目录同样属于误注入。
	deviceNamespacePfx = `\\.\`
)

// NormalizeDataDir 把宿主注入的数据目录归一化成 SQLite 能打开的形态。
//
// # 为什么必须做
//
// 实测结论（backend 里跑过一次性对照测试）：把 PRAGMA 从 DSN 查询串
// 改成显式 PRAGMA 语句后仍然失败 —— 所以【不是】DSN 用第一个 '?'
// 分隔路径/参数导致的截断，而是驱动的路径处理层本身不接受
// '\\?\' 这种 Win32 命名空间形态，直接返回 SQLITE_CANTOPEN，
// 而它被包装成了 "unable to open database file: out of memory (14)"。
//
// DBX 新版（2026-12 起）在 Windows 上注入的 DBX_PLUGIN_DATA_DIR 形如
//
//	\\?\C:\Users\<user>\AppData\Roaming\com.dbx.app\plugin-data\com.vyrnax.translation
//
// 这个形态对普通 Win32 文件 API 完全可用（os.MkdirAll 都成功，所以
// 「目录在不在、能不能写」这类自查全部通过），但 modernc.org/sqlite 打不开它，
// 报的是：
//
//	unable to open database file: out of memory (14)
//
// 这是驱动对 SQLITE_CANTOPEN 的误导性文案，与内存毫无关系。
// 于是用户看到的是「请检查插件数据目录的读写权限」，而权限完全正常、
// translation.db 也好好在原处 —— 升级后突然「数据不可用」，极难自查。
//
// # 为什么是「去前缀」而不是别的方案（三种都实测过）
//
//   - 保留前缀、把 PRAGMA 从 DSN 查询串改成显式 PRAGMA 语句 → 仍同样失败；
//   - 对路径做百分号编码 → 无效：实测驱动【不会】解码 %xx，
//     编码只会得到一个真实存在的错文件名（把数据写到一个空库里，比报错更糟）；
//   - 去掉前缀 → 打开成功，journal_mode 仍是 WAL（DSN 参数照常生效）。
//
// # 取舍
//
// 去掉前缀会失去「超过 MAX_PATH(260)」的长路径支持。可接受：
// 插件数据目录在 %APPDATA% 之下，实际长度远不到上限；
// 而保留前缀的后果是数据库【完全打不开】，那是更严重的失效。
//
// 非 Windows 原样返回：那里 '\' 是合法的文件名字符，按 Windows 规则裁剪
// 会把真实路径改坏。空串同样原样返回，由调用方判空。
//
// 具体裁剪规则拆在 trimWindowsNamespace 里（见该函数注释为什么要拆）。
func NormalizeDataDir(p string) string {
	if runtime.GOOS != "windows" {
		return p
	}
	return trimWindowsNamespace(p)
}

// trimWindowsNamespace 去掉 Windows 的 verbatim / 设备命名空间前缀。
//
// 与平台无关的纯字符串函数 —— 如果把裁剪逻辑和 GOOS 判断揉在一个函数里，
// 单元测试在 Linux CI 上会全部走「原样返回」分支，看着全绿其实什么都没验；
// 拆开后 CI 能覆盖裁剪规则，平台门控只剩一行、由真机冒烟负责。
func trimWindowsNamespace(p string) string {
	switch {
	case strings.HasPrefix(p, verbatimUNCMarker):
		// \\?\UNC\server\share\data → \\server\share\data
		// 必须排在通用 verbatim 分支【之前】：只剥掉 `\\?\` 会得到
		// `UNC\server\share`，那已经不是任何合法路径了。
		return `\\` + strings.TrimPrefix(p, verbatimUNCMarker)
	case strings.HasPrefix(p, verbatimPrefix):
		// \\?\C:\Users\... → C:\Users\...
		return strings.TrimPrefix(p, verbatimPrefix)
	case strings.HasPrefix(p, deviceNamespacePfx):
		// \\.\C:\... → C:\...
		return strings.TrimPrefix(p, deviceNamespacePfx)
	}
	return p
}
