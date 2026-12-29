# Shopee Automation Skills · v1.0.0-rc.2

[English](README_EN.md) · [安装](docs/installation.md) · [验收边界](docs/verification.md) · [安全](SECURITY.md)

将用户有权使用的拼多多商品资料整理为英文 Shopee 全球商品。三个 Agent Skills 可各自安装。浏览器和生图由宿主提供，Python 工具处理证据、审批、定价和接口。**此版用于离线验收。真实 Shopee API 仍属实验功能。**

## 三分钟体验
在解压后的仓库根目录执行。需要 Python 3.9 或更高，建议 3.12。Windows 激活命令见安装说明。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python doctor.py
python examples/demo.py
```

最后出现 OFFLINE SIMULATION OK 即已完成模拟。样例打印临时目录，可打开其中的 英文版/预览/来源对照 查看 13 张对照板。示例全部是人工构造的测试数据，不能用来上架或证明图片质量。不需要 API 密钥。运行测试用 python -m unittest discover -s tests -v。

## 安装与使用

激活同一 Python 环境后执行 python install.py。若已有同名技能，请使用独立环境，不要覆盖。重启宿主，在会话中说明虚拟环境解释器的位置。

| Skill | 示例指令 | 输出 |
|---|---|---|
| [采集](skills/shopee-material-collector/SKILL.md) | 只采集这个商品链接，保存至 products，标出无法核实的参数。 | 原图、SKU、文案、COLLECTED_READY |
| [套图](skills/shopee-english-image-builder/SKILL.md) | 根据这个目录制作英文套图，先展示样图。 | 9 主图、每 SKU 一图、1–12 屏详情与审核资料 |
| [上架](skills/shopee-global-product-uploader/SKILL.md) | 只做预检和模拟，展示价格与库存。 | 请求预览、摘要、可选模拟回读 |

[上手](docs/quick-start.md) · [浏览器](docs/browser-setup.md) · [生图](docs/image-generation.md) · [定价](docs/pricing.md) · [直连](docs/shopee-api-setup.md) · [VPS](docs/vps-deployment.md) · [恢复](docs/troubleshooting.md) · [交接格式](docs/workflow.md)

默认不会传图或创建商品。全球商品创建不含店铺发布。仅处理已获得相应使用权的图片、文案及品牌，遵守平台要求。本项目与平台无隶属关系。
