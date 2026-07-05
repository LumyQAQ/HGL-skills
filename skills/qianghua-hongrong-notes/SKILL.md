---
name: qianghua-hongrong-notes
description: Use when整理围猎C强化营课程、复盘课、洪榕直播、洪攻略会议记录、录音转文字 docx/txt/md，或需要按投资笔记风格生成详细课程笔记、下周观察方案、城门立木/市场龙/仓位设计。
---

# 强化营/洪榕直播笔记生产线

## Copyright

Copyright (c) 2026 Ziran Feng / yydhYYDH. All rights reserved. Personal installation, learning, and non-commercial use are permitted under the repository `LICENSE`; commercial use, resale, redistribution, or removal of this notice requires written permission.

## Core Rule

把课程内容整理成“学习笔记 + 围猎C观察框架”，不是荐股清单。涉及当期市场、个股、板块、仓位时，必须写成观察锚、条件剧本和风险边界。

## Quick Start

1. 若输入是 `.docx`，先运行 `scripts/init_note_project.py` 提取 transcript 并创建输出目录。
2. 读取 transcript、用户提供的风格样本（如有）、必要的洪榕/围猎C skill；没有外部样本时使用本 skill 内置风格指南。
3. 若任务包含“下周/当前市场/板块/个股”，必须联网或用 `scripts/market_quote.py` 等可靠行情工具核对最新 A 股数据。
4. 按 `references/workflow.md` 的固定步骤提炼：主线、概念、故事、问答、板块、城门立木、仓位剧本。
5. 用 `assets/course-note-template.md` 作为母稿骨架，动态填充课程内容。
6. 用 `scripts/build_course_docx.py` 生成 DOCX。中文字体固定宋体，英文和数字固定 Times New Roman。
7. 用 documents/pdf 渲染工具抽查首页、中段、末页；未渲染验证，不要声称完成。

## Required Output

默认输出三件套：

- Markdown 母稿
- DOCX 文档
- PDF 或 PNG 渲染预览

目录建议：

`outputs/<date-or-course-slug>/`

## What To Read

- Read `references/workflow.md` for the step-by-step production process.
- Read `references/style-guide.md` for note voice, structure, and forbidden phrasing.
- Read `references/market-data-checklist.md` when the note needs current market context.
- Use `assets/course-note-template.md` as the reusable draft skeleton.

## Scripts

Use bundled scripts from this skill directory:

```bash
python3 scripts/init_note_project.py <source.docx> --out-root outputs
python3 scripts/build_course_docx.py <note.md> --output <note.docx>
python3 scripts/market_quote.py 603662 688507 688787
```

`init_note_project.py` extracts raw transcript text and creates a template Markdown draft. `build_course_docx.py` converts finished Markdown into a simple DOCX with 宋体 for Chinese and Times New Roman for English/numbers.
`market_quote.py` fetches A 股/港股行情 with retry, cache, and fallback providers.

## Safety

- Never present stock names as buy recommendations.
- Use “观察锚 / 候选城门 / 条件确认 / 失效条件 / 仓位剧本”.
- If using current market data, cite sources.
- Preserve course stories and teacher-specific metaphors when the user asks for detailed notes.
- Keep formatting simple unless the user explicitly asks for redesign.
