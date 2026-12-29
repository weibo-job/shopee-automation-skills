# English Image Handoff Contract

上架流程只读取当前 goods_id 目录中经批准的英文套图和审计证据。

## 正式图片

- `英文版/已确认/主图/`：9 张 800×800，顺序对应 `MAIN-01` 至 `MAIN-09`。
- `英文版/已确认/SKU图/`：每个入选源 SKU 一张 800×800，`source_order`、源名、英文名、实际款式和文件一一对应。
- `英文版/已确认/详情图/`：1–12 张独立完整屏，宽 900、高 901–1800 的独立竖屏，保持批准顺序。

文件名不决定顺序；`工作文件/delivery-manifest.json` 是唯一正式顺序。manifest 使用 `本地规范` schema 2，三个批准均为 `APPROVED`。

## 必需审核文件

- `工作文件/delivery-manifest.json`
- `工作文件/asset_audit_receipt.json`
- `工作文件/coverage_receipt.json`
- `工作文件/source_comparison_index.json` 与 `英文版/预览/来源对照/<screen_id>.jpg`：每屏同时呈现正式图、主原图、全部辅助原版图与白底图，并区分纯重新生成图和直接保留原图商品像素的排版图；只有后者标明实际商品像素来源。索引绑定 screen contract、各来源、审核板和正式图的 SHA。
- 产品认知卡、白底审核、screen contract、正式成图的 390px 位图审核预览、逐图决定及整套位图总览保存在工作文件或其明确引用路径中；不要求 HTML、网页预览或渲染截图。

`asset_audit_receipt.json` 必须列出每个正式文件的 `asset_group`、`final_file`、`final_sha256` 和实际视觉结论。`coverage_receipt.json` 必须引用同一审核文件与 SHA，并满足 `本地规范` 的人物/交互和真实场景覆盖合同。
逐图审核还须有 `source_comparison`：当前审核板路径及 SHA、人工实看结果、具体观察与时间。脚本只验证引用完整、文件未变，不得把并排生成成功当作主体审核通过。

## 完成标记

`IMAGE_SET_APPROVED` 由 `scripts/approve_image_set.py --mark-approved` 生成，绑定：

- 当前 `COLLECTED_READY`
- `delivery-manifest.json`
- `asset_audit_receipt.json`
- `coverage_receipt.json`
- manifest 中每个正式交付文件的当前 SHA-256

任一绑定文件改变后旧标记失效。后续上架 Skill 必须重新运行验证器，不能只检查标记文件是否存在。
