# Collection Contract

本合同定义套图 Skill 和上架 Skill 可依赖的采集交付。路径均相对商品 ID 目录。

## 必需路径

- `原版素材/主图/`
- `原版素材/详情图/`
- `原版素材/SKU图/`
- `评价商品图/`
- `采集证据/`
- `采集证据/review_manifest.json`
- `采集证据/main_manifest.json`
- `采集证据/detail_manifest.json`
- `采集证据/sku_manifest.json`
- `采集证据/source_scan_*.json`（至少两份，文件名使用可排序的轮次编号）
- `商品信息.json`
- `英文标题.txt`
- `英文描述.txt`
- `source-design-language.md`
- `workflow_state.json`

每个图片 manifest 是 JSON 数组。每项至少包含：

```json
{
  "source_order": 1,
  "source_url": "https://...",
  "local_file": "原版素材/主图/001.jpg",
  "sha256": "64位小写SHA-256",
  "download_status": "complete"
}
```

SKU manifest 还应包含 `source_sku_name`、`english_sku_name` 和 SKU 对应关系。无图 SKU 必须明确记录复用的原版图片，不能通过漏掉 SKU 解决。

## 评价商品图补充合同

默认精选 5–8 张不同角度或有效细节的相关实拍，最多 8 张；达到精选目标即停止，不要求遍历全部评价。不足 5 张时按实际数量保留并说明原因，不用重复或近似角度凑数。

评价图片与商家原图分开：原件存于商品根目录 `评价商品图/`，清单为 `采集证据/review_manifest.json`。每项除图片manifest通用字段外，保存 `review_reference`（评价链接/可定位标识）、`image_order_in_review`、`relevance_reason`、`view_angle`（拍摄角度/细节）；`local_file` 以 `评价商品图/` 开头。相同图只存一份，全部来源关系保留在 `review_sources`。无相关图时清单为空数组。

在 `商品信息.json.review_collection` 记录查看范围、精选停止条件或终点证据、精选数量、覆盖角度、状态（精选完成〔非全量〕/已查看无相关图/受限或部分完成）、受限原因及未达精选目标的待补采项；`workflow_state.json.evidence_sha256` 增加评价manifest的当前SHA。评价图不计入商家主图/详情/SKU及两轮稳定扫描的四组清单，不改变源SKU。

现有 `validate_collection.py` 不校验本补充合同；交接前另行检查评价图归属、下载状态、文件、尺寸、SHA及来源映射。达到精选目标后不因其余评价未浏览而记为未完成；若精选目标未满足且访问受限，或保留图存在下载失败，必须保留实际状态并报告，不能将现有校验通过表述为评价图全量采完。旧资料包不因规则更新自动回补或改写完成标记。

## 商品信息

`商品信息.json` 至少包含：

```json
{
  "schema_version": 1,
  "goods_id": "123456789",
  "source_url": "https://...goods_id=123456789",
  "scan_evidence": {
    "stable": true,
    "consecutive_matching_passes": 2
  },
  "title": {
    "english": "Evidence-backed English title",
    "character_count": 36,
    "evidence": ["facts.product_type"]
  },
  "description": {
    "english": "Evidence-backed English description.",
    "word_count": 4,
    "evidence": ["facts.product_type"]
  },
  "skus": [
    {
      "source_order": 1,
      "source_name": "源款式名",
      "english_name": "English option",
      "source_price": 10.0,
      "source_currency": "CNY",
      "selling_price": null,
      "price_rule": "deferred_to_listing",
      "pricing_status": "pending_pricing",
      "stock": 100,
      "stock_source": "default_100",
      "source_image": "原版素材/SKU图/001.jpg"
    }
  ],
  "facts": []
}
```

素材采集不检查、不追问、不等待重量，缺少重量不影响验收；销售价在本阶段留空，使用 `selling_price=null`、`price_rule=deferred_to_listing`、`pricing_status=pending_pricing`。源价格与币种仍须有据；后续上架阶段独立处理定价，不将采集完成视为售价或物流验证通过。

`scan_evidence` 的稳定结论必须能由 `采集证据/` 中实际保存的逐轮记录复核。`facts` 每项应记录事实、来源、适用 SKU、证据类型及能否用于文案。

每份 `source_scan_*.json` 至少包含：

```json
{
  "scan_evidence": {
    "full_scroll": true,
    "reached_region_end": true
  },
  "groups": {
    "main": [{"source_order": 1, "source_url": "https://..."}],
    "detail": [],
    "sku": [{"source_order": 1, "source_url": "https://..."}],
    "video": []
  }
}
```

`reached_region_end` 表示已实际经过当前商品的完整详情区域，可由商品详情末尾或结合详情内容边界确认的实际页面底部证明；同时保存终点截图和滚动记录。

校验器直接比较最后两份扫描中四组的 `source_order` 和 `source_url`；两轮有序清单不一致时不得生成完成标记。

## 状态

`workflow_state.json` 至少包含 `goods_id`、`current_stage`、`collection_complete`、`evidence_sha256` 和 `updated_at`。采集完成时：

- `current_stage` 为 `collected`
- `collection_complete` 为 `true`
- `evidence_sha256` 是非空对象，绑定 manifests、商品信息、英文标题、英文描述和设计语言的当前 SHA-256

`COLLECTED_READY` 是校验器生成的 JSON，不是人工状态。任何被绑定文件改变后，旧标记自动失效，必须重新验证。

## 校验补充
每轮 source_scan_001.json、source_scan_002.json 等均需独立保存 sku_snapshot 数组。逐项从当轮记录提取 source_order、source_name、source_price、source_currency、stock、stock_source、source_image 七个字段，顺序与最终 skus 一致。每个 manifest 中的 source_url 和 source_order 必须与对应组完全一致。用连续编号，保留末两轮。主图、详情、SKU 对应 main、detail、sku，video 即使为空也须记录。所有路径相对商品根，无符号链接。页面同一图片重复出现时可复用下载文件，清单保留有效位置及来源，排除推荐区。失效链接重新获取并重跑两轮。先人工核验再 seal，后续修改需重新验收。
