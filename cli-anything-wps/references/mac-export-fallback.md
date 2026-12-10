# macOS export fallback（cli-anything-wps）

上游 `harness-anything-mac` 的 `core/export.py` 只实现 WPS COM 分支（`KWPS.Application` 等），mac 上 `export render` 会直接抛 `WPS COM 自动化不可用`。`utils/office_backend.py` 虽然有 LibreOffice 转换，但 export 没用它。

## 修复（本地补丁，别改上游文件再 pip install，会被覆盖）

1. 给 venv 装依赖：`<venv>/bin/pip install python-docx`
2. 编辑 `<venv>/lib/python3.14/site-packages/cli_anything/office/core/export.py`：
   - 在 `def export(` 前插入 `_export_libreoffice(project, output_path, preset_info, overwrite, fmt, extension, preset)`：
     - 只接受 `preset_info["doc_type"] == "writer"`，否则抛 RuntimeError（calc/impress 上游无实现）
     - 用 `docx.Document()` 遍历 `project["content"]`：`heading`→`add_heading(text, level=min(level,4))`、`paragraph`→`add_paragraph`、`page_break`→`add_page_break`、`list`→`List Bullet`、`table`→`add_table` 填 `rows`；未知 type 且有 text 就当段落
     - 临时目录写 `export.docx`，找到 soffice（`shutil.which("soffice")`，兜底 `/Applications/LibreOffice.app/Contents/MacOS/soffice`）
     - `subprocess.run([lo, "--headless", "--nologo", "--nofirststartwizard", "--convert-to", fmt, "--outdir", tmp, docx_path], check=False, timeout=180)`，取 `tmp/export.<fmt>` 移到目标路径；失败把 stderr 前 300 字进 RuntimeError
     - 返回 `{"output", "format", "extension", "preset", "file_size", "method": "libreoffice-headless"}`，`finally` 清临时目录
   - 把开头 `if not COM_AVAILABLE: raise RuntimeError(...)` 改成 `if not COM_AVAILABLE and os.name == "nt": raise ...`
   - 在 `extension = preset_info["extension"]` 之后、`os.makedirs(...)` 之前加：
     `if not COM_AVAILABLE and os.name != "nt": return _export_libreoffice(project, output_path, preset_info, overwrite, fmt, extension, preset)`
3. 导出预设里 docx/doc/pdf/txt/html 走这里；xlsx/xls/csv/pdf-calc/pptx/ppt/pdf-impress 在 mac 仍不支持。

## 验证

```bash
cli-anything-wps --json --project p.json export render out.pdf -p pdf
# 检查返回 method == libreoffice-headless、file_size > 0；用 read_file 读 PDF 确认正文在
```

## 注意

- 补丁绑定安装路径；重装/重建 venv 后必须重打，函数可从当前已安装包复制。
- 这是 writer 单应用下的局部解，不是上游支持；别在文档里宣称 mac 原生支持 pptx/calc 导出。
- 只渲染 heading/paragraph/list/table/page_break：`image` 等无 text 的元素、样式/分栏等排版信息会被丢掉，导出后 PDF 里没有图片、版面可能简化。含图片或复杂排版的文档不要走这条（用 Windows + WPS COM 或 officecli），导出后用 read_file 抽取核对正文与页数，不要只看 file_size 认为成功。