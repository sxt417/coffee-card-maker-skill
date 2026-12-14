---
name: coffee-card-maker-skill-3-0
description: 咖啡风味混色卡 3.0。默认用 384 层叠渐变自动变化构图，按风味强弱生成豆卡，支持按编号选择 036、037、038、040、212、211、191、384、421 九种混色构图，保留原版雾染与绽放，支持中文和英文的沉浸式、上文下图 3:4 豆卡，输出 PNG 和 JSON。适用于新版风味视觉、抽象混色、参考渐变风格和同豆多方案对照。
---

# Coffee Card Maker 3.0

## 生成前

- 用户要正式豆卡且未指定模板时，先询问「用上文下图还是沉浸式？」。同时做中英文时只需选择一次。用户已指定模板、提供明确版式参考或要求两种时直接采用。
- 两种模板都需要咖啡名、按强弱排序的 2–8 个风味和语言（zh 或 en）。上文下图还需要国家或地区、处理法。只问缺失项。保留产地、庄园、批次、品种和处理法原意，不补造产品信息。
- 用原词解析色板，把与语言相符的完整译名传给显示字段，两组风味数量、顺序一致。同一方案的双语、双模板出图共用原词、处理法和 seed。先生成第一张并读取 JSON 的 composition_seed，再传给同组其余版本。信息模板国家仅显示一次，咖啡名去掉重复的国家前缀。中文标题按语义单元加空格。
- 用户只想测试风格或对比版本时可以用明确标识的示例数据。测试构图时固定模板、风味和强度，逐张变化 seed。比较不同模式时只改模式。

## 模板文字

- 3.0 两种模板默认采用推荐组合。中文豆名和产地用宋体 SC，风味与处理法用资源圆体 Medium。英文豆名和产地用 Baskerville 斜体，风味与处理法用 Avenir Next Medium。保留原有字号。
- 默认省略 `--font-profile`。缺少对应系统字型时自动使用内置组合。要跨设备统一时都指定 `--font-profile portable`。GitHub 版仅附带 3.0 字体。复现旧版字体须自行准备旧版字库，再指定 `--font-profile legacy`。复现 JSON 时检查 typography.font_profile 和实际字体，若环境不同需说明字型可能有差异。
- 沉浸式标题、风味在渐变上统一用白字，仅整张渐变极浅时统一用黑字。由渲染器自动判断。
- 上文下图保持白底黑字。1080px 宽的豆卡默认用 36px 排风味，长列表按完整风味词分两行。末行底边对齐处理法，勿手工缩小或挤压列宽。

## 风味与构图

中文和英文的上文下图、沉浸式豆卡均默认使用 **384 层叠渐变**（`--gradient-style flow --pattern diffuse --diffusion-profile 384 --visual-intensity balanced`）。默认自由构图，省略 seed，每张独立抽取非零种子。不必询问构图。明确指定编号、名称或相应构图特征时使用下表。图案决定亮区、色块、留白和颗粒分布，色相来自当前咖啡风味。除非用户给定配色，不要额外套用参考图的蓝色或粉色。保留风味强弱顺序。

| 要求 | 参数 | 效果 |
| --- | --- | --- |
| 默认、雾染、柔焦、层叠渐变 | `--diffusion-profile 384` | 沿用 384 的柔和度、明暗层次和颗粒，动态安排光区、流向与交界位置 |
| 明确要求原四款自动选择 | `--diffusion-profile auto` | 依照色板自动选择 036、037、038、040 |
| 036 | `--diffusion-profile 036` | 大片浓色从一侧向浅色边缘扩散 |
| 037 | `--diffusion-profile 037` | 两侧色域在中间宽幅交融，适合冷暖搭配 |
| 038 | `--diffusion-profile 038` | 斜向铺色、浅色角落，颗粒最轻 |
| 040 | `--diffusion-profile 040` | 同色系浓淡变化，主色饱满，颗粒更明显 |
| 212 斜向透光 | `--diffusion-profile 212` | 斜向掠过的细亮纹，右上和下方有透光区域 |
| 211 交叉柔光 | `--diffusion-profile 211` | 宽纵向光柱与右侧弧光交汇，下方自然晕开 |
| 191 薄雾 | `--diffusion-profile 191` | 平缓的大片颜色，左下角点色，底部浅弧 |
| 421 花瓣叠色 | `--diffusion-profile 421` | 左下、右上两片浓色错开，中间留出浅色通道 |
| 原版雾染 | `--pattern drift` | 保留早期 3.0 雾染的分布与随机种子效果 |
| 绽放 | `--pattern bloom` | 从画外向内层叠扩散 |
| 柔和、均衡、浓郁 | `--visual-intensity soft`、`balanced`、`expressive` | 调整明度和色度 |

### 384 的构图与复现

- 只指定 384 时按自由构图执行。花香倾向舒展，莓果倾向聚集，柑橘倾向弧形扩散，茶感倾向流动，巧克力和坚果倾向平缓铺陈。风味影响选择概率，每一类仍能出现多种构图。
- 同一支豆子要求多张备选时分别运行，保留对应 JSON。整套豆卡并排检查色块重心、光区和方向，若相邻卡明显雷同，仅重做重复的卡片。不要给整套豆卡统一指定 seed 0。
- 用户要求复现某张时，沿用原来的风味、顺序、强度、处理法及 JSON 中的 composition_seed。明确要求原版固定 384 或参考图原始布局时才传 `--seed 0`。明确给出 seed 的优先使用。
- 其他八个编号沿用原处理方式。指定其原图方向用 seed 0。421 与原有绽放分别调用，只有柔焦雾染使用 `--diffusion-profile`。

只在明确要求复用 2.0 效果时使用 `--gradient-style semantic_fields` 或 `--gradient-style airy_mesh`，此时省略 `--pattern`，若没有旧字库，请加 `--font-profile portable`。精确对照原始 2.0 元数据时直接使用原版技能。

## 执行与交付

在技能目录执行，依赖 Python 3、NumPy、Pillow。下列是两个独立示例，输出路径请换成用户工作区的绝对路径。

```bash
python3 scripts/render_gradient.py --template-style info_panel --language zh \
  --country 埃塞俄比亚 --coffee-name "古吉 乌拉嘎" --processing-method natural \
  --flavors "蓝莓,玫瑰,白桃,柠檬" --display-flavors "蓝莓,玫瑰,白桃,柠檬" \
  --pattern diffuse --diffusion-profile 384 --output /tmp/coffee-flow.png

python3 scripts/render_gradient.py --template-style classic --language en \
  --coffee-name "Guji Uraga" --processing-method natural \
  --flavors "蓝莓,玫瑰,白桃,柠檬" --display-flavors "Blueberry,Rose,White Peach,Lemon" \
  --pattern diffuse --diffusion-profile 384 --output /tmp/coffee-classic.png
```

默认输出 1080 × 1440。可传 `--colors` 逐项覆盖基础色，`--seed` 重现构图，`--grain` 控制颗粒。保留同名 JSON。检查实际图像的主色、交界处、字色、断行和裁切，核对 JSON 中的风味顺序、匹配来源与质检结果。若文字跨越强明暗交界影响阅读，换 seed 或调整构图后复查。交付可预览的 PNG 和元数据路径。

需要调整字体、处理法图标或检查版式时阅读 [排版规范](references/visual-spec.md)。分析新参考、调节算法或核对面积时阅读 [混色引擎](renderer/gradient-engine.md)。
