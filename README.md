# Coffee Card Maker 3.0

输入豆名和按强弱排序的 2–8 个风味，生成一张 3:4 咖啡豆卡。每次输出一张 1080 × 1440 PNG 和一份记录配色、构图、字体及质检结果的 JSON。

| 沉浸式 · Classic | 上文下图 · Info panel |
| :---: | :---: |
| ![巴拿马波奎特瑰夏，中文沉浸式](examples/classic.png) | ![巴拿马波奎特瑰夏，中文上文下图](examples/info-panel.png) |
| ![Boquete Geisha, classic](examples/classic-en.png) | ![Boquete Geisha, info panel](examples/info-panel-en.png) |

这四张豆卡用同一组风味「玫瑰、橘子、蓝莓、柠檬」与相同的构图种子 `11`，方便对照两种版式和语言。

## 3.0 的变化

- **384 层叠渐变**。主风味决定主色，其他风味逐层融入。每次生成都会重新安排亮区、色块重心与流向。想保留同一构图时，复用 JSON 里的 `composition_seed`。
- **九种构图**。可指定 036、037、038、040、191、211、212、384 或 421，也可选择原版雾染和绽放。[查看每种混色的特点](SKILL.md#风味与构图)
- **中英文排版**。沉浸式优先用白字，整张渐变极浅时才用黑字。上文下图把处理法和风味放在同一白色信息区，1080 像素宽时风味默认字号为 36 像素，长列表按完整词组换行。

## 安装与使用

下载包含 3.0 的分支 ZIP 并解压，将包含 `SKILL.md` 的目录命名为 `coffee-card-maker-skill-3-0`。将该目录放入 Codex 的 `~/.codex/skills/` 或 Claude Code 的 `~/.claude/skills/`。支持导入本地技能的客户端也可以直接导入这个目录。

在技能目录内用 Python 3.10 或更高版本安装依赖，建议使用虚拟环境。

```bash
python3 -m pip install -r requirements.txt
```

在支持 Skill 的对话中试试这条指令。

> 用 Coffee Card Maker 3.0 做一套巴拿马波奎特瑰夏的豆卡。水洗，风味从强到弱是玫瑰、橘子、蓝莓、柠檬。中英文各做沉浸式和上文下图两张，四张共用构图种子 11。

## 直接运行

```bash
python3 scripts/render_gradient.py \
  --template-style info_panel --language zh \
  --country 巴拿马 --coffee-name "波奎特 瑰夏" --processing-method washed \
  --flavors "玫瑰,橘子,蓝莓,柠檬" --display-flavors "玫瑰,橘子,蓝莓,柠檬" \
  --seed 11 --output out/boquete.png
```

省略 `--seed 11` 即可尝试新的构图。英文版保留原始风味输入，使用 `--display-flavors` 指定英文译名。

```bash
python3 scripts/render_gradient.py \
  --template-style classic --language en \
  --coffee-name "Panama Boquete Geisha" --processing-method washed \
  --flavors "玫瑰,橘子,蓝莓,柠檬" --display-flavors "Rose,Orange,Blueberry,Lemon" \
  --seed 11 --output out/boquete-en.png
```

## 字体和兼容性

样张在 macOS 上使用宋体 SC 与资源圆体，英文使用 Baskerville 斜体与 Avenir Next Medium。系统字型不齐时会自动使用内置组合。跨设备制作同一套豆卡时，建议统一指定 `--font-profile portable`。

仓库附带 Noto Serif SC、资源圆体、Libre Baskerville 和 Onest，见[字体许可文件](assets/fonts/licenses/)。系统字体、试用字体和 2.0 旧字库均未包含。复现 2.0 渐变时可以使用 `--gradient-style semantic_fields --font-profile portable`。若要完全沿用旧排版，请自行准备[旧版字体](references/visual-spec.md)。

[生成规则](SKILL.md) · [混色引擎](renderer/gradient-engine.md) · [2.0 源码](https://github.com/sxt417/coffee-card-maker-skill/tree/9500fef6dcf3c2667021b18e6355ba58348c801d)
