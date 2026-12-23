# Inkognito · 手写工作台

**把手写内容放回你自己的纸上。** 选一份空白 PDF 或一张图片，检查自动推荐的书写区域，填入正文，导出保留原背景的手写风 PDF。换一份记录单也能用，无需修改 Python 坐标。

[快速开始](#快速开始) · [效果图](#效果图) · [复用底版](#复用底版) · [Codex Skill](#codex-skill) · [命令行](#命令行) · [常见问题](#常见问题)

![本机工作台，在记录单上选择区域并调整笔迹](docs/studio.png)

## 快速开始

准备 Python 3.10 或更高版本、Git 和浏览器。也可以从 GitHub 下载 ZIP，解压后在项目根目录打开终端，跳过前两行。

```bash
git clone https://github.com/Carricy/inkognito.git
cd inkognito
python -m venv .venv
```

Windows PowerShell 下直接使用虚拟环境的解释器。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/studio.py
```

macOS 或 Linux 下使用以下命令。

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/studio.py
```

浏览器会打开 [本地工作台](http://127.0.0.1:8765/)。保持终端运行，完成后按 Ctrl+C 退出。端口被占用时在启动命令后加 `--port 8766`。使用 `--no-browser` 可以只启动服务。

1. **选择背景**。上传多页 PDF、PNG 或 JPEG。首次体验可以选 [示例记录单](examples/paper.png)。
2. **核对选区**。点击编号矩形或下拉菜单切换栏目。遇到双栏、题号或表格，删除不准确的选区，再点「＋ 框选区域」拖出矩形。
3. **填写正文**。每个区域独立输入，回车另起一段。上下页切换时内容保留，空白区不会写入文字。
4. **调整笔迹**。用右侧滑块选择粗细、大小、字间距和凌乱度。左侧预览显示区域位置，最终笔迹请看导出的 PDF。
5. **生成并下载**。检查原有标题、表格边线和换页位置。需要修改时直接回到工作台调整，再次导出。

## 效果图

左侧是自定义记录单的实际导出页，右侧是八页示例的手绘表格和时序图。点击图片可放大。数据均为排版演示。

| 自定义底版与手写正文 | 表格与时序图 |
| --- | --- |
| ![实验记录单输出](docs/result.png) | ![通道表和时序图](docs/timing.png) |

<details open>
<summary>PLC 指令、分式、根号和上下标</summary>

<img src="docs/formula.png" alt="手写指令与起动电流公式" width="650">

</details>

## 复用底版

在工作台点击「保存布局」下载 `layout.json`。下次先选择相同背景，再点击「导入布局」，即可恢复矩形、已填正文和四个滑块。换成新实验时，替换正文即可。JSON 内含原文，请按原始材料保管。

- **多页 PDF** 保留原页数和各页显示尺寸，支持横竖页混排。旋转页会先统一为阅读方向。原 PDF 的其他内容和元数据可能保留，导出文件不会自动匿名化。
- **扫描件与照片** 依据亮暗分布寻找横向留白。单张图片保持比例，短边按 595.32 pt 换算。先裁掉桌面、校正透视，通常能得到更准确的选区。
- **复杂表单** 推荐框按留白生成。可提取文字的 PDF 会尝试沿用附近的标题。工具没有 OCR，也不判断问题答案。多人签字栏、竖线分隔的小单元格和密集横线需要人工核对。

## Codex Skill

将本项目放进 Codex 的 skills 目录，目录名使用 `inkognito`，确保执行脚本的 Python 环境已安装依赖。入口为 [SKILL.md](SKILL.md)。重新加载后，将空白底版、实验材料与下列文字一起发送。

```text
请使用 $inkognito 生成手写风 PDF。
背景：附件中的空白记录单.pdf
实验：位移与电压关系
指导书：附件中的实验指导书
实验数据：附件中的原始记录
字体粗细：7
字体大小：5
字间距：4
凌乱度：7
补充要求：沿用原有栏目，保留未填写的签字栏，图表缩小靠左。
```

Skill 会按背景逐页核对栏位，整理用户提供的资料并调用本地渲染器。单独运行工作台时由使用者输入正文。没有自定义底版时，也可选通用普通版（4 页）或综合版（8 页）。

## 命令行

以下命令假设已激活虚拟环境。也可以把 `python` 换成快速开始中对应的解释器路径。

```bash
python scripts/render.py examples/custom.json output/custom.pdf
python scripts/render.py examples/plc.json output/plc.pdf --seed 597
```

处理自己的底版时，先提取选区，填写生成的 JSON 中各区的 `text`，再运行第二条命令。检测脚本为防止覆盖修改，会拒绝写入已存在的布局文件。

```bash
python scripts/detect.py private/paper.pdf private/layout.json
python scripts/render.py private/layout.json output/report.pdf
```

### 布局格式

```json
{
  "background": "paper.pdf",
  "style": {"字体粗细": 7, "字体大小": 5, "字间距": 4, "凌乱度": 7},
  "regions": [
    {"page": 1, "name": "实验目的", "rect": [65, 156, 490, 250], "text": "观察输出电压随位移的变化。"}
  ]
}
```

`background` 相对 JSON 所在目录解析。页码从 1 开始。矩形按左、上、右、下填写，原点在页面左上角，单位为 pt，72 pt 等于 1 英寸。自定义区域可以跨不同页面，每个矩形只属于一页。选区不要重叠。工作台导出的是文字布局，进阶图形请用命令行渲染。

| 参数 | 工作台初值 | 增大后的效果 |
| --- | --- | --- |
| 字体粗细 | 7 | 加重笔画 |
| 字体大小 | 5 | 增大字形，空间不足时会尝试缩小 |
| 字间距 | 4 | 拉开相邻字形 |
| 凌乱度 | 7 | 增加基线、倾角和字距变化 |

四项均接受 1 到 10 的整数。命令行省略 style 时采用较规整的默认值 5、4、8、3。相同环境下使用相同输入和 seed 便于对比效果。

### 手绘图表

在 JSON 顶层加入 `graphics`。坐标以页面为基准，图形须落在允许书写的区域内。请预留空白，图形不会自动挤开正文。

```json
{
  "graphics": [
    {
      "type": "table", "page": 1, "x": 80, "top": 325,
      "widths": [100, 60, 60, 60], "heights": [28, 28],
      "rows": [["位移/mm", "0", "1", "2"], ["电压/mV", "0", "12", "24"]]
    }
  ]
}
```

| 类型 | 用法 |
| --- | --- |
| label | 用 text、x、top、size 指定图题或单行标签 |
| table | widths 对应各列，heights 对应各行，rows 存放字符串 |
| timing | events 设置时间点及相对横坐标，channels 使用从 0 开始的事件索引描述高电平区间 |
| plc | columns 分列存放指令和操作数，col_width 设置列距 |
| star_delta | 星形与三角形起动的四组专用公式，positions 设置位置，暂不支持任意 LaTeX |

完整参数见 [综合示例](examples/plc.json)。模拟指令仅用于展示排版。

### 通用版与实现

不指定 background 时，用 `report_type` 选择「普通」或「综合」。正文栏目为字符串数组，每项一段。

| 内容 | 字段 |
| --- | --- |
| 预习 | purpose、principle、equipment、steps、notes |
| 记录 | process、data |
| 结果 | analysis、discussion |
| 综合版附加栏 | principle_more、steps_more、data_more、discussion_analysis、conclusion |

ReportLab 生成单独的手写层。中文先提取轮廓再做字形变化，英数字采用 Caveat。表格线按整行整列绘制。PyMuPDF 将带墨色变化的透明图层叠到背景上。新增手写内容以图像保存，编辑时请回到布局 JSON。

## 常见问题

- **没有推荐框或推荐框压住标题**　手动框选空白处即可。没有推荐框也可以从零开始。
- **提示越界**　扩大选区、缩小字号，或把段落拆到另一个区域。不会自动新增背景页。
- **缺少字形**　可把有权使用、覆盖所需字符的 TrueType 字体放到 `assets/local.ttf` 并重启。该文件已被 Git 忽略。
- **需要保护哪些文件**　工作台仅监听本机回环地址，处理过程使用临时目录。不要把私有底版、报告、笔迹素材或导出的 JSON 提交到仓库。建议使用已忽略的 `private/` 和 `output/` 目录。通过其他应用发送附件时，按该应用的隐私设置处理。

## 测试与字体

运行 `python -m unittest discover -s tests -v`，检查自定义底版、旋转页、边界、通用版和笔触规则。

随附的中文字体为 [Zhi Mang Xing](assets/OFL.txt)，英数字体为 [Caveat](assets/caveat-OFL.txt)。两个链接分别指向原始字体许可。请遵守所用底版、字体及素材的授权范围。
