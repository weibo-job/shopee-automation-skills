# 数据交接
每款使用独立数值 ID 目录。所有商品内引用采用相对路径与正斜杠，JSON 使用 UTF-8，禁止符号链接。工作目录位于仓库外。三个阶段只共享商品目录，不共享安装路径。

1. [采集约定](../skills/shopee-material-collector/references/collection-contract.md)。seal.py 校验末两次扫描、来源与 SKU 快照，生成工作状态及 COLLECTED_READY。
2. [图片约定](../skills/shopee-english-image-builder/references/image-handoff-contract.md)。白底审核、逐图审核、场景覆盖、逐屏方案与对照板共同形成 IMAGE_SET_APPROVED 的证据链。
3. 上传前复算上述证据。在商品目录新建 listing.json 单独记录定价参数、重量和类目，不改商品信息.json。方案摘要绑定配置、价格和审批。remote-state.json 专用于实际写入状态。旧版缺少快照、白底或逐屏审批的目录须按原件复审，不提供跳过标记的兼容模式。
