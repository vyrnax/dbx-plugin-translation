package store

import (
	"os"
	"path/filepath"
	"runtime"
	"testing"
)

// TestTrimWindowsNamespace 覆盖 Windows 命名空间前缀的裁剪规则。
//
// 测的是 trimWindowsNamespace（纯字符串函数），不是 NormalizeDataDir：
// 后者带 GOOS 门控，在 Linux CI 上会直接原样返回 ——
// 断言若写在外层函数上，这套规则在非 Windows CI 上等于完全没测（看着全绿）。
func TestTrimWindowsNamespace(t *testing.T) {
	cases := []struct {
		name string
		in   string
		want string
	}{
		{
			// 线上真实形态：DBX 新版在 Windows 上注入的数据目录
			"verbatim 绝对路径",
			`\\?\C:\Users\Lenovo\AppData\Roaming\com.dbx.app\plugin-data\com.vyrnax.translation`,
			`C:\Users\Lenovo\AppData\Roaming\com.dbx.app\plugin-data\com.vyrnax.translation`,
		},
		{
			// UNC 必须走专属分支：只剥 `\\?\` 会得到 `UNC\server\share`，
			// 那不是合法路径，而且不会报错，只会把数据写到别处
			"verbatim + UNC → 还原成双反斜杠开头",
			`\\?\UNC\fileserver\dbx\data`,
			`\\fileserver\dbx\data`,
		},
		{"设备命名空间", `\\.\C:\Users\x\data`, `C:\Users\x\data`},
		{"普通绝对路径不动", `C:\Users\x\AppData\Roaming\dbx`, `C:\Users\x\AppData\Roaming\dbx`},
		{"相对路径不动", `data`, `data`},
		{"空串不动", "", ""},
		{"单个反斜杠开头不误伤", `\share`, `\share`},
		// 注意：`\\?\` 前缀本身不含字母，不存在大小写变体，别误以为下面这条覆盖了它
		{"小写盘符照常裁前缀", `\\?\c:\a\b`, `c:\a\b`},
		{
			// 只有【开头】才是命名空间前缀；中后段出现同样的字符序列属正常路径
			"路径中间出现前缀不动",
			`C:\a\\?\b`,
			`C:\a\\?\b`,
		},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			if got := trimWindowsNamespace(c.in); got != c.want {
				t.Errorf("trimWindowsNamespace(%q) = %q, 期望 %q", c.in, got, c.want)
			}
		})
	}
}

// TestNormalizeDataDir_PlatformGuard 钉住「非 Windows 一律原样返回」。
//
// 为什么要专门测：'\' 在 Linux/macOS 上是合法文件名字符，
// 若门控写反或日后有人"顺手"删掉 GOOS 判断，一个真名叫 `\\?\data` 的目录
// 会被裁成 `data`，表现为「数据库静默换到另一个空库」——比直接报错更糟。
func TestNormalizeDataDir_PlatformGuard(t *testing.T) {
	const weird = `\\?\C:\Users\x\data`
	got := NormalizeDataDir(weird)
	if runtime.GOOS == "windows" {
		if got != `C:\Users\x\data` {
			t.Errorf("Windows 上应裁掉前缀，实际 %q", got)
		}
		return
	}
	if got != weird {
		t.Errorf("非 Windows（%s）必须原样返回，实际 %q", runtime.GOOS, got)
	}
}

// TestOpen_VerbatimDataDir 是最贴近线上故障的回归测试：
// 宿主注入带 `\\?\` 前缀的数据目录时，store.Open 必须仍能正常建库。
//
// 只在 Windows 上有意义（非 Windows 上 `\\?\...` 是个合法的怪目录名，
// 归一化本就不该动它），其余平台显式 Skip ——
// 否则测试"通过"但其实什么都没验。
func TestOpen_VerbatimDataDir(t *testing.T) {
	if runtime.GOOS != "windows" {
		t.Skip("verbatim 前缀是 Windows 专有形态，非 Windows 上无意义")
	}
	dir := t.TempDir()
	// 修复前：这里会失败，报 "unable to open database file: out of memory (14)"
	s, err := Open(`\\?\` + dir)
	if err != nil {
		t.Fatalf("带 verbatim 前缀时 Open 失败: %v", err)
	}
	defer func() { _ = s.Close() }()

	// Path() 必须已是不带前缀的形态，否则后续所有文件操作都仍在裸前缀下
	want := filepath.Join(dir, "translation.db")
	if s.Path() != want {
		t.Errorf("Path() = %q, 期望 %q", s.Path(), want)
	}
	if _, err := os.Stat(s.Path()); err != nil {
		t.Errorf("Path() 指向的文件不可 stat: %v", err)
	}
	// 真写进去，证明打开的就是那个已存在的库，而不是另一个空文件
	if _, err := s.db.Exec(`CREATE TABLE IF NOT EXISTS zzprobe(x)`); err != nil {
		t.Errorf("写入失败: %v", err)
	}
}

// TestOpen_VerbatimReusesExistingData 验证「升级后数据没丢」：
// 先用普通路径建库写数据，再用带前缀的同一目录打开，必须读到同一条数据。
//
// 这正是用户最担心的事 —— 报「数据存储不可用」时他们会以为历史全没了。
func TestOpen_VerbatimReusesExistingData(t *testing.T) {
	if runtime.GOOS != "windows" {
		t.Skip("同上")
	}
	dir := t.TempDir()

	s1, err := Open(dir)
	if err != nil {
		t.Fatalf("首次打开失败: %v", err)
	}
	if _, err := s1.db.Exec(`INSERT INTO meta(key,value) VALUES('probe','keepme')`); err != nil {
		t.Fatalf("写入失败: %v", err)
	}
	_ = s1.Close()

	s2, err := Open(`\\?\` + dir)
	if err != nil {
		t.Fatalf("带前缀重新打开失败: %v", err)
	}
	defer func() { _ = s2.Close() }()

	var v string
	if err := s2.db.QueryRow(`SELECT value FROM meta WHERE key='probe'`).Scan(&v); err != nil {
		t.Fatalf("读不到原数据（说明打开的是另一个库）: %v", err)
	}
	if v != "keepme" {
		t.Errorf("读到的值 = %q, 期望 keepme", v)
	}
}
