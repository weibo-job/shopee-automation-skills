# 商户操作与恢复
本版接口按既有工作流实现，未经真实环境验证。先到 https://open.shopee.com/ 对照当前应用授权、商户级签名、媒体上传主体、分页、类目参数、字段名和回读格式。发现差异请停止，先适配与测试。脚本仅支持商户级身份、单层 Variant、按顺序逐图上传、基础商品与 SKU 初始化。多层规格、站点发布及旧商品编辑不在范围。资料不齐或无法独立核实即停。

## 授权与预检
使用专用私密环境设置 SHOPEE_PARTNER_ID、SHOPEE_PARTNER_KEY、SHOPEE_MERCHANT_ID、SHOPEE_TOKEN_FILE（仓库外、仅本人可读的私密目录中的新文件绝对路径）。程序不自动加载 .env。使用应用登记的回调完成商户授权，将临时代码置入 SHOPEE_CODE，运行 python scripts/transport.py exchange，立即清空代码。刷新用 python scripts/transport.py refresh，过期不自动重试。不得将凭证发给聊天工具。

经授权后用 python scripts/metadata.py get_category 获取可用类目。get_attributes 和 get_brand_list 的第二个参数是查询 JSON，如 '{"category_id":202}'，须按账户实际要求调整。确认末级类目、必填属性、品牌权限、仓库、包装尺寸与物流。将 references/listing.example.json 复制为商品目录的 listing.json，替换所有示例值，category_evidence 与 currency_evidence 记录实际依据。weights 按源序列出每个 SKU 的克数与测量依据。pricing.currency 为已核实目标币种，cny_per_unit 为每单位币值对应人民币。线性计价详见 listing.py 的 price。升降折扣和费用影响实际售价，务必人工复算。

## 真实写入前
先运行 python scripts/listing.py "PRODUCT" 及同命令追加 --simulate。核对商户、原件、计价、库存和目标市场。仅在确认当前接口与返回结构、商品和用户授权后，单次会话设置 SHOPEE_API_SCHEMA_VERIFIED=yes 和 SHOPEE_CONFIRM_GOODS_ID 为本商品编号。执行 python scripts/listing.py "PRODUCT" --apply PLAN_SHA256，摘要来自当前预览。随即清空两项。不得使用示例或人工伪造回执。禁止多个客户端同时提交同一商品。

## 回读与恢复
每次写前记录 pending，成功后保存远端图片 ID 和商品 ID。读超时最多三次，写入无自动重试。没有 pending 且计划不变时可经授权恢复，跳过确认成功的步骤。若 pending 是 SKU 初始化，程序先读模型，已有结果则只校验。若创建超时、传图结果不明或检测到重号，保留状态文件、锁和日志，后台按商品编码核实，人工对账后再决定恢复；不要清空状态、猜测 ID 或重复提交。异常退出残留锁先确认无运行进程并备份。
远端字段严格比较可能因返回结构不同而停止；此时商品可能已创建。程序只确认结构。后台逐张核对主图、详情顺序、变体选项、商品图、价格、货币和库存，保存 remote-review.json，记录商户、商品 ID、审核人、时间、逐项证据和结论。实看缺失时不得报告最终通过。

## 可选 VPS
SHOPEE_CONNECTION_MODE=vps 通过 OpenSSH 别名 shopee-helper 发送白名单请求。服务端使用相同 transport.py rpc，私密凭证与 token 全部留在服务端，以独立非特权用户和仅限该命令的 SSH 密钥运行。客户端仍需设置商户编号。先用只读查询核对，禁止连接陌生服务器。
