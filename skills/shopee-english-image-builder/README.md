# shopee-english-image-builder · 1.0.0-rc.2

本目录为完整单包，不依赖相邻 Skill。输入商品证据仍须由前一阶段提供。仅在受信任的工作目录操作。请先阅读 SKILL.md。

## 安装与检查
1. 使用 Python 3.9+，建议 3.12。在技能目录外运行 python3 -m venv venv 并执行 source venv/bin/activate。Windows 使用 py -3 -m venv venv，后续 python 可替换为虚拟环境内 Scripts 下的 python.exe。
2. 进入解压后的 shopee-english-image-builder 目录，运行 python -m pip install -r requirements.txt，再运行 python doctor.py。脚本在本目录下执行，PRODUCT 替换为以商品 ID 命名的目录绝对路径。
3. 将整个同名目录复制到 Codex 的技能根（默认 ~/.codex/skills，设置 CODEX_HOME 时为其 skills 子目录）或 ~/.claude/skills。已存在同名版本时停止，另选隔离环境。重启宿主并指定上述 Python 解释器。不要把商品资料与密钥放在技能目录。
4. 输入须为已采集的完整商品目录。用 python scripts/validate_collection.py "PRODUCT" 检查，并核对 COLLECTED_READY。配置参考图工具，阅读 references/provider.md 和 references/subject-review.md。按 SKILL.md 实际制作和审核，最后运行 python scripts/approve_image_set.py "PRODUCT"。

首次体验没有商品数据时，使用整包的 examples/demo.py 离线生成测试资料。它不需要密钥，不能作为真实审批。单包不提供虚构的商品数据。

## English
Install Python 3.9+ and run python -m pip install -r requirements.txt followed by python doctor.py from this folder. Copy the entire folder into an unused slot in your host's skills directory. Keep the folder name unchanged. Restart your host with the same interpreter. Read SKILL.md for required product evidence. No live account was tested.
