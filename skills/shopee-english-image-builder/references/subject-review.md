# 主体一致性：以差异证据复核

当前任务可生成后自行审核。审核时重新打开原版与当前成图，先找差异，不沿用生图提示词、自评或上一轮 PASS 推断。脚本只检查证据、状态和哈希，不会识别产品，也不能证明审美或主体一致。

## 每张都执行

1. **绑定正确来源。** 核对 goods_id、SKU、左右件、开合状态和视角，选能直接证明本图结构的原版。白底图和营销图都必须有原版依据，不能只与其他生成图互相证明。营销图再对照所用白底，白底如漂移也要撤回。
2. **先整体，再局部。** 将原版与成图的商品区域按可比尺度并排，不拉伸、不镜像修正差异；再放大关键连接、孔位、接口、标识、材质/色款和佩戴关系。分别保存整体对照和关键局部对照的实际截图。放大不能恢复原本不存在的细节，模糊或遮挡无法辨识时不得推断通过。
3. **写具体观察。** 记录各部位在原图与成图的形态、相对位置和可核实差异。
4. **明确失败与未知。** 错误是 FAIL，看不清或证据不足是 UNCERTAIN，都不能进入批准清单。NOT_APPLICABLE 只允许确实不适用的标识/真人使用检查，并说明原因，不能掩盖被遮挡的关键身份特征。光照变化不等于改色；允许自然阴影和透视，不要求像素完全相同，也不用单个相似度分数判定。
5. **按依赖返修。** 单图错误只修该图；白底基准或共用身份依据错误时，暂停并复查所有实际引用该基准的产物，不能让错误随整套复制。按各图使用的白底路径/版本确定影响范围，不无故重做其他已通过文件。新文件、新来源或新版本均重新检查。

记录每张营销图实际使用的白底路径/哈希（沿用 `subject_reference_file`，多张时在现有方案补充列表）；审核后才能写 `product_form_verified=true`。视觉发现错误时，即使其他标志、尺寸和脚本通过也必须拒绝。

## 机器可核验记录

在现有 `localization_audit.json.files[]` 的每张图记录中增加 `subject_review`，不另造一套批准状态。`source_file/source_sha256` 必须指向本图主要原版，`final_file/final_sha256` 指向当前输出。所有路径相对 `package_dir` 或用绝对路径。

```json
{
  "source_file": "原图/source.png",
  "source_sha256": "实际原图SHA",
  "final_file": "英文版/02_详情图/001.png",
  "final_sha256": "实际成图SHA",
  "subject_review": {
    "reviewer": "current-task",
    "source_sha256": "本次审核原图SHA",
    "final_sha256": "本次审核成图SHA",
    "overview": {"file": "英文版/_audit/001-overview.png", "sha256": "对照图SHA"},
    "details": {"file": "英文版/_audit/001-details.png", "sha256": "局部对照图SHA"},
    "checks": {
      "silhouette": {"status": "PASS", "source_observation": "原版可见的具体轮廓与比例", "final_observation": "成图对应观察", "reason": "逐项比较依据"},
      "structure": {"status": "PASS", "source_observation": "部件数量、连接和关键开孔", "final_observation": "对应观察", "reason": "逐项比较依据"},
      "sku_appearance": {"status": "PASS", "source_observation": "本SKU色款与材质", "final_observation": "对应观察", "reason": "区分自然光照与色款变化"},
      "markings": {"status": "NOT_APPLICABLE", "source_observation": "本视图确无标识", "final_observation": "未新增标识", "reason": "此视图不适用"},
      "usage_relation": {"status": "NOT_APPLICABLE", "source_observation": "静物展示", "final_observation": "静物展示", "reason": "无人物交互"}
    }
  }
}
```

示例文字只能作为字段说明，实际记录必须换成看图结果。需要多张原图证明时沿用方案中的原图清单并在观察中定位原图与部位，不能用无关来源补字段。`overview` 与 `details` 须是实际打开过、分别展示整体与局部的对照图，不得复制一张图假装两种证据。

白底阶段沿用现有白底审核 JSON，以 `files` 保存同样逐图结构，执行：

```bash
python scripts/validate_subject_review.py "<PRODUCT>/工作文件/white-audit.json" --white-background
```

该命令要求 4–5 个不同文件且不同字节的白底输出、每张真实原版和完整审核证据；不要求不同原图数量或不同角度数量。它不证明复制后改几个像素就是独立生成，仍须真实生成记录与视觉核验。

白底与正式图审核分别写入 工作文件/white-audit.json 和 工作文件/asset_audit_receipt.json。所有图片路径相对商品目录。每张正式图的 source_file 必须与对应逐屏主原图一致。
