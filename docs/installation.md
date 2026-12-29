# 安装
解压至可写、无同名 Skill 的目录。默认只操作安装目标中尚不存在的目录。不要将项目和商品资料嵌套。

macOS/Linux 见首页。Windows PowerShell 可直接用解释器，无需改变执行策略。

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe doctor.py
.venv\Scripts\python.exe examples/demo.py
.venv\Scripts\python.exe install.py
```

- Codex 默认目标 ~/.codex/skills，Claude Code 使用 --host claude，目标 ~/.claude/skills。自定义技能根用 --dest。实际加载路径以宿主配置为准。
- 单装示例 python install.py --skill shopee-material-collector。单独 ZIP 已包含同名目录与 requirements.txt，解压后安装该依赖，再将该目录放入空闲技能根即可。脚本不需要其余两个包。
- python doctor.py --dest PATH 检查完整三件套。单装只运行相应入口 --help。运行脚本时应使用已安装 Pillow 的同一解释器。多环境用解释器绝对路径。
- 升级先备份并另选空目录，保留历史商品和审批。不要同时启用同名版本。

设置 CODEX_HOME 时优先使用其 skills 子目录。显式 --dest 优先级最高。单包解压后保留原目录名，进入该目录运行 python doctor.py。整包可用 python doctor.py --dest PATH --skill shopee-material-collector 单独检查某个安装。--live-config 仅检查本地配置，不发起请求。
