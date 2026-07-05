# HGL Skills

这是一组用于洪攻略/围猎C复盘的 Codex skills，目标是让其他 Codex 用户安装后获得接近当前本地环境的复盘、课程笔记和行情条件分析效果。

> Copyright (c) 2026 Ziran Feng / yydhYYDH. All rights reserved. See [LICENSE](LICENSE) and [COPYRIGHT.md](COPYRIGHT.md).

## Included Skills

- `hong-rong-perspective`：洪榕视角的 A 股市场、板块、城门立木、双龙、H333 与风险复盘框架。
- `weilie-c-mentor`：围猎C交易导师，用于主线、龙头、整体性行情、结构行情、节奏和仓位主动性判断。
- `qianghua-hongrong-notes`：强化营/洪榕直播/复盘课笔记生产线，支持 transcript 初始化、Markdown 母稿和 DOCX 输出。

## Install

默认安装到 Codex 个人 skills 目录：

```bash
git clone https://github.com/yydhYYDH/HGL-skills.git
cd HGL-skills
bash install.sh
```

如果你的 Codex 使用其他 skills 目录：

```bash
bash install.sh --target "$HOME/.codex/skills"
```

安装后重启 Codex 或开启新线程，让 skills 重新被发现。

## Repository Layout

```text
skills/
  hong-rong-perspective/
  weilie-c-mentor/
  qianghua-hongrong-notes/
scripts/
  validate_package.py
install.sh
manifest.json
```

## Optional Dependency

`qianghua-hongrong-notes/scripts/build_course_docx.py` 需要 `python-docx`。Codex 自带运行时通常已包含；如果本机 Python 缺失，可执行：

```bash
python3 -m pip install python-docx
```

`market_quote.py` 只使用 Python 标准库，但行情接口需要网络可用。

## Smoke Test

```bash
bash -n install.sh
python3 scripts/validate_package.py
python3 skills/hong-rong-perspective/scripts/market_quote.py --help
python3 skills/qianghua-hongrong-notes/scripts/init_note_project.py --help
```

## Notes

- 这些 skills 输出的是学习复盘、观察锚、条件剧本和风险边界，不构成投资建议。
- `hong-rong-perspective` 内的本地绝对路径是构建来源记录，安装用户不需要拥有那些原始文件。
- 如果用户提供自己的课程样本、备忘录或历史复盘，`qianghua-hongrong-notes` 会优先学习用户样本；没有样本时使用包内风格指南。

## Copyright

本仓库内容版权归 Ziran Feng / yydhYYDH 所有。允许个人安装、学习和非商业使用；未经书面授权，不得商用、再分发、转售或移除版权声明。详见 [LICENSE](LICENSE)。
