# 故障排查与维护手册

> 这份文档记录的是**修过的问题**和**验证过的状态**，不是推测。
> 遇到问题先查这里，别从头摸索一遍。

---

## 0. 快速诊断：先跑这个

```bat
启动(调试模式).bat
```

它会保留控制台窗口，显示完整报错。**双击 `启动.bat` 出问题时，永远先用调试模式复现一次** —— 因为无控制台窗口时很多错误会被静默吞掉。

---

## 1. 启动不了的三种情况

### 1.1 `.venv` 不存在

**症状**：双击启动器一闪而过，或者提示找不到 `pythonw.exe`。

**原因**：虚拟环境被删除（磁盘清理、重装系统、误删目录）。

**修复**：

```bat
cd /d "D:\大肥鱼\生成\综合实验\formula-conversion-tool"
uv venv --python 3.12 .venv
uv pip install --python ".venv\Scripts\python.exe" -r requirements.txt
```

或者直接双击 `install.bat`（它会问 `Start now?`，可以答 `n`）。

**耗时**：依赖约 2 GB，5–15 分钟。

### 1.2 启动器 `.bat` 不见了

**症状**：项目目录里只有 `run.py`，没有 `启动.bat`。

**原因**：启动器是 `install.bat` 生成的，如果安装流程没跑完，或者文件被删，就没了。

**修复**：手动创建，见 [附录 A](#附录-a启动器源码)。

### 1.3 启动器存在但报「系统找不到指定的路径」

**症状**：cmd 窗口一闪，报 `The system cannot find the path specified.`

**原因**：`.bat` 文件用了 **LF 换行**而不是 CRLF。Windows cmd 不认 LF。

**修复**：把文件转成 CRLF。用 VS Code 右下角切换 `CRLF`，或者：

```bash
sed -i 's/$/\r/' 启动.bat
```

**这个坑踩过两次**（2026-11-27、2026-12-05），写生成脚本时务必指定 CRLF。

---

## 2. 启动时报错

### 2.1 `AttributeError: 'NoneType' object has no attribute 'encoding'`

**症状**：只在**双击启动**时出现，命令行 `python run.py` 一切正常。

**原因**：`pythonw.exe` 没有控制台时，`sys.stdout` / `sys.stderr` 是 `None`。
而 `doclayout_yolo`（`pix2text` 的依赖）会读 `sys.stdout.encoding`：

```python
if WINDOWS and sys.stdout.encoding != "utf-8":
```

**修复**：**已经在 `run.py` 顶部处理了**（第 13–45 行），用一个 `_Null` 替身对象顶替 stdout。
**这个修复必须在任何第三方库 import 之前执行**，所以它写在文件最前面，不要改动顺序。

### 2.2 `ImportError: cannot import name 'resolve_model_key' from 'rapidocr'`

**原因**：`rapidocr` 3.10+ 删掉了 `resolve_model_key`，但 `cnstd`（pix2text 依赖）还在用。

**修复**：`requirements.txt` 已经锁定 `rapidocr==3.9.2`。
**不要升级 rapidocr**，除非 pix2text 更新到兼容版本。

### 2.3 `ModuleNotFoundError: No module named 'src'`

**原因**：从别的目录启动，或者 `run.py` 里的 `sys.path` 插入被破坏了。

**修复**：`run.py` 第 44 行附近有 `sys.path.insert(0, str(ROOT))`，确认它还在。
启动器用了 `cd /d "%~dp0"` 先切到项目目录，这也保证了路径正确。

### 2.4 `ImportError: Module use of python311.dll conflicts with this version of Python`

**症状**：Python 启动就炸，任何脚本都跑不了。

**原因**：环境变量 `PYTHONPATH` 被别的软件污染了。
**本机的具体情况**：大肥鱼桌宠（`dsh-pet-standalone-webm-chat`）会把 `PYTHONPATH` 设成它的 `_internal` 目录，那里有 `python311.dll`，会抢 3.12 的 `_socket.pyd`。

**修复**：清空这三个环境变量——

```powershell
$env:PYTHONPATH=''
$env:PYTHONHOME=''
$env:PYTHONSTARTUP=''
```

**验证**：`python -c "import socket"` 不报错即可。

---

## 3. 当前验证过的环境状态

> 快照时间：2026-12-05，实测通过。

| 组件 | 版本 | 说明 |
|---|---|---|
| Python | 3.12.16 | **必须是 3.12**，3.14+ 装不了 onnxruntime |
| PySide6 | 6.12.1 | GUI 框架 |
| torch | 2.15.0+cpu | CPU 版，够用 |
| pix2text | 1.1.7 | 公式识别核心 |
| rapidocr | 3.9.2 | **锁死，不能升级** |

**启动验证**：

```bash
.venv/Scripts/python.exe -c "import pix2text, rapidocr, PySide6, torch, src.main"
```

六个模块全部导入成功 = 环境正常。

---

## 4. 目录说明

```
formula-conversion-tool/
├── .venv/                    # 虚拟环境（不入 git）
├── src/
│   ├── main.py               # 程序入口
│   ├── engine.py             # 识别引擎
│   ├── capture.py            # 截屏
│   ├── export_word.py        # 导出 Word
│   ├── matrix_fix.py         # 矩阵格式修正
│   ├── omml_fix.py           # OMML 修正
│   └── ui/                   # 界面组件
├── run.py                    # 开发启动脚本（含 stdout 修复）
├── install.bat               # 一键安装
├── 启动.bat                   # 正常启动（无控制台）
├── 启动(调试模式).bat          # 调试启动（有控制台）
└── requirements.txt
```

---

## 5. 首次启动会下载模型

**约 400 MB**，从 Hugging Face 拉取，耗时 1–3 分钟。
下载后缓存在 `%USERPROFILE%\.cache\huggingface\`，之后启动约 12 秒。

**国内网络慢**：设镜像

```powershell
$env:HF_ENDPOINT='https://hf-mirror.com'
```

---

## 附录 A：启动器源码

### `启动.bat`

```bat
@echo off
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -W ignore run.py
```

### `启动(调试模式).bat`

```bat
@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting in DEBUG mode (console visible)...
echo.
".venv\Scripts\python.exe" -W ignore run.py
echo.
echo === Program exited ===
pause
```

**两者都必须用 CRLF 换行。**

---

## 附录 B：重装依赖的完整命令

```powershell
cd "D:\大肥鱼\生成\综合实验\formula-conversion-tool"

# 1. 建环境
uv venv --python 3.12 .venv

# 2. 装依赖
uv pip install --python ".venv\Scripts\python.exe" -r requirements.txt

# 3. 验证（六项全 OK 才算成功）
.venv\Scripts\python.exe -c "import pix2text, rapidocr, PySide6, torch, src.main"

# 4. 试启动
.venv\Scripts\python.exe -W ignore run.py
```

---

## 附录 C：踩过的坑（时间线）

| 日期 | 问题 | 根因 | 修复 |
|---|---|---|---|
| 2026-11-22 | 双击启动必崩，命令行正常 | pythonw 无控制台，`sys.stdout` 为 None | `run.py` 顶部加 `_Null` 替身 |
| 2026-11-22 | `resolve_model_key` 导入失败 | rapidocr 3.10+ 删了该函数 | 锁 `rapidocr==3.9.2` |
| 2026-11-27 | cmd 报「找不到路径」 | `.bat` 用 LF 换行 | 转 CRLF |
| 2026-12-05 | 启动器全消失、`.venv` 不见了 | 环境被清理 | 重建 venv + 依赖，重写启动器 |
| 2026-12-05 | 项目里多出 `CON` 文件 | git push 时输出重定向到 Windows 保留设备名 | 删除该文件 |

---

**维护提示**：这份文档的每条内容都对应一次真实故障。改代码前先看这里，避免把已经修好的坑再踩一遍。
