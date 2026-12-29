# 新用户验收
先按首页运行离线示例，找到打印出的 10001 目录。进入 skills/shopee-global-product-uploader，将下列 PRODUCT 换成该目录绝对路径。

```sh
python scripts/listing.py "PRODUCT"
python scripts/listing.py "PRODUCT" --simulate
```

核对两条 SKU、库存各 4、首款价格 23.48、第二款 26.01（以示例公式为准）。复制整个样例到另一工作区并保留原编号，替换其中一张正式图后重新模拟，应在发出请求前停止。不要将模拟审批移入真实任务。
