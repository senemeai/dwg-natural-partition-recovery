---
name: dwg-natural-partition-recovery
description: Analyze exploded DWG/DXF drawings by first identifying real natural drawing panels, then enumerate every canonical display-property fingerprint inside each panel and create a partition-plus-property block plan or lossless grouped output. Entity type names, geometry type, direction, and rotation never participate in property equality. Use whenever the user asks to divide a DWG into drawing areas, count natural regions, group entities by property within each area, recover exploded fills, or process multiple layouts/panels. Do not use fixed grids or coarse connectivity clusters as final regions.
compatibility: Requires Python 3.10+ and ezdxf. DWG input requires an installed DWG-to-DXF converter such as ODA File Converter; DXF input can be analyzed directly.
---

# DWG 自然图面分区与分区属性成块

## 目标

将一张炸开或普通 DWG/DXF 按真实图纸版式拆成自然图面单元，然后在每个单元内找全模型空间目标实体的规范化显示属性，按 `(自然分区, 规范化属性指纹)` 建立独立块计划或输出。源文件只读，任何目标实体都不能漏掉。

核心顺序：

```text
源图只读建档
→ 识别自然图面分区
→ 全量登记目标实体
→ 忽略对象类型名称、几何类型、方向和旋转角度
→ 分区内枚举全部规范化显示属性
→ 按分区+属性生成块计划
→ 一次性写回
→ 守恒与 DWG 往返验证
```

## 触发场景

当用户提到“DWG 分区”“自然图面”“炸开填充”“按区域合并线”“同属性线成块”“统计每个区域属性”“恢复填充块”或提供 DWG/DXF 要求处理时使用本 Skill。

## 不得使用的替代方案

以下方法只能做辅助索引，不能直接产出最终分区：

- 固定大小网格；
- 单纯 LINE 中点聚类；
- 粗空间连通簇；
- 整张图外接矩形；
- 单一图层或单一属性的包围盒；
- 仅凭句柄连续性；
- 仅凭线段距离、数量或密度；
- 仅凭 HATCH、INSERT 或历史样本猜测。

## 自然分区判定规则

### 1. 分区是什么

分区是图纸中实际独立的一个图面单元，例如独立平面图、楼层图、户型图、局部放大图、节点详图或横向重复图面。分区不是一个算法簇，而是可以被图纸使用者识别的版式单元。

### 2. 证据优先级

按下列顺序检查，并综合判断：

1. **图框/标题栏/图签**：闭合矩形、内外框、标题栏、说明栏、图签边界是最强证据。
2. **标题与文字锚点**：楼层名、户型名、平面图名、详图名、重复说明、图签文字。
3. **重复版式**：相同图框尺寸、标题相对位置、说明栏、尺寸标注排布或建筑模板重复出现，通常表示并列自然图面。
4. **整体包围盒与空白带**：图面之间存在贯穿性的空白带时，作为分隔辅助证据；空白带本身不能单独决定分区。
5. **主图/局部图关系**：主平面图、局部放大图、节点图只要形成独立版式单元，就分别分区；单纯尺寸文字、房间名、引线和说明不单独成区。
6. **LINE 密度与局部尺度**：只用于补充边界和发现漏掉的图面，不得凌驾于图框和版式证据。

### 3. 判定一个分区必须回答

- 这是一个完整或相对完整的独立图面吗？
- 是否有独立图框、标题、图签、重复版式或明确边界？
- 与相邻图面能否说明为什么分开？
- 是否只是标注、尺寸、图例或说明栏？
- 是否把同一图面错误拆碎，或把多个独立图面错误合并？

### 4. 横向/纵向重复图面

不要因为多个单元的 LINE 互相靠近就合并。若标题、说明栏、图框和版式按横向或纵向重复，应以重复单元为分区。东莞万科棠樾别墅案例中，重复版式确认了 9 个自然分区；装修图案例中，人工校准为 123 个自然分区。两者都说明自然分区数量不能由少数粗连通簇代替。

### 5. 分区输出

每个分区输出：

```json
{
  "partition_id": "P001",
  "bbox": [xmin, ymin, xmax, ymax],
  "title_text": [],
  "evidence": ["frame", "repeated_layout", "title_anchor"],
  "line_count": 0,
  "status": "candidate|confirmed|review"
}
```

没有足够证据时标记 `review`，不要把算法猜测包装成确定结论。

## 目标实体全量登记与属性归一化

模型空间中的目标实体必须全量登记。至少保存句柄、对象类型、原始几何、几何包围盒、图层、颜色、显式线型、有效线型、线宽、所属分区和稳定签名。对象类型和几何信息用于无损写回与守恒验证，但不得参与“是否同属性”的判断。

规范化属性指纹 AF 只取与显示属性一致性有关的字段：

```text
(layer, color, explicit_linetype, effective_linetype, lineweight)
```

以下字段明确排除在 AF 之外：

```text
entity_type        # LINE、ARC、CIRCLE、INSERT 等对象类型名称
geometry_type      # 直线、圆弧、圆、块参照等几何类别
rotation           # 旋转角度
angle/direction    # 几何方向
start/end/center   # 几何位置
radius/length      # 几何尺寸
handle             # 句柄
```

因此，在同一自然分区内，只要规范化显示属性完全一致，无论对象是直线、圆弧、圆还是块参照，无论旋转了多少角度、朝向如何，都进入同一个属性组。分组时不得把对象类型字段产生的“圆弧”“圆”“块参照”等开头名称当成属性差异。

`BYLAYER`、`BYBLOCK` 等继承值必须保留显式值，并解析实际有效显示值；是否一致按上述规范化字段逐项比较。数量很少、长度很短、方向特殊或旋转角度不同，都不能跳过。

分区内必须枚举实际出现的所有规范化 AF，不使用属性白名单。单个目标实体独有的 AF 也要建立任务。

## 分区+属性成块规则

最终唯一键：

```text
(partition_id, exact_attribute_fingerprint)
```

规则：

- 同一分区 + 同一 AF：所有目标实体直接放入同一独立块计划；
- 对象类型、圆弧/圆/直线/块参照名称、旋转角度、方向和形状不得把同一 AF 拆开；
- 不同分区 + 同一 AF：必须分成不同块；
- 同一分区 + 不同 AF：必须分成不同块；
- 不按距离、纹理、形状、线数、对象类型或评分二次删实体；
- 保留每个原实体的几何类型、几何参数和显示属性；不要把 ARC/CIRCLE/INSERT 改画成 LINE，也不要猜测 PAT 代替原始对象。

推荐无损表达为原实体集合复制到独立块定义，再用块引用替代该组模型空间实体。块内可以同时包含 LINE、ARC、CIRCLE、INSERT 等不同对象类型，只要它们位于同一自然分区且规范化 AF 完全一致。若用户明确要求真实 HATCH，必须另行进行真实 CAD 可见性验证，不能用块或窄 SOLID 冒充 HATCH。

## 可恢复执行

运行目录至少包含：

```text
manifest.json          # 源哈希、版本、参数
line_index.jsonl       # 一次性 LINE 索引
partition_plan.json    # 自然分区计划
block_plan.jsonl       # 分区+属性任务
checkpoint.json         # 阶段状态和心跳
reports/               # 统计与验证报告
```

启动时按源 SHA-256、算法版本和参数哈希查找未完成任务。已完成且摘要一致的阶段直接跳过；过期 `running` 状态恢复为 `pending`。禁止因为进程中断而重读、重算、重写全部 DXF。

推荐阶段：

1. `inventory`：建立源文件和非 LINE 实体基线；
2. `index`：一次性登记所有 LINE；
3. `partition`：生成自然分区计划；
4. `attribute`：逐分区枚举 AF；
5. `plan`：生成分区+AF 块计划；
6. `build`：所有计划完成后一次性写回；
7. `validate`：完成守恒和往返验证。

## 验证红线

必须满足：

```text
源目标实体数 = 索引目标实体数
               = 分区目标实体总数
               = 分区+AF 计划实体总数
               = 输出块内目标实体总数
```

并且：

- 每个源句柄只归属一个分区和一个块；
- 原对象类型、几何参数、图层、颜色、线型、线宽保持一致；
- 旋转角度和方向只用于几何守恒，不得参与 AF 分组；
- 未纳入本次目标集合的 HATCH、TEXT、MTEXT、LWPOLYLINE、代理对象等非目标实体基线不被意外修改；
- 输出 DWG 能重新转换为 DXF 并正常解析；
- 块结构、句柄和 ENDBLK/SEQEND 结构完整；
- 任一验证失败都不得交付。

## 脚本

使用 `scripts/analyze_partitions.py` 做只读分析：统计实体、提取文字锚点、按候选图面输出报告。脚本不修改源文件。

```bash
python scripts/analyze_partitions.py input.dxf --output-dir outputs/run-001
```

DWG 先用 ODA File Converter 转为 DXF，再运行脚本。自然分区候选必须结合报告中的图框、标题和重复版式人工确认；确认后再生成 `partition_plan.json` 和 `block_plan.jsonl`，不得直接把脚本的粗聚类数量当作最终分区数。
