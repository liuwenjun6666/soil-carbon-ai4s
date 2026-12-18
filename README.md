# SoilCarbon Translator Lab

面向土壤孔隙、微生物碳利用效率（CUE）、微生物 CO₂ 固定和土壤有机碳稳定化研究的 **Codex 学术翻译 Skill**，以及一个可发布到 GitHub Pages 的 AI4S 证据图谱项目。

项目不是“英文替换成中文”的提示词集合。它要求先按论文定义区分概念，再保留数值、单位、同位素、统计信息、引文位置与证据强度。22 篇 DOI 文献库用于回查代表论文的原始术语，不用于擅自给用户译文添加参考文献。

## 项目内容

```text
soil-carbon-ai4s/
├─ soil-carbon-academic-translator/   可安装、可调用的完整 Skill
├─ data/papers.json                  22 篇 DOI 文献的唯一源数据
├─ scripts/analyze.py                分析、SVG、网页数据生成
├─ scripts/verify_dois.py            Crossref DOI/题名/年份核验
├─ tests/                            Skill 审计与数据分析测试
├─ docs/                             GitHub Pages 静态站点
├─ .github/workflows/pages.yml        Pages 部署工作流
└─ SUBMISSION.md                     作业提交字段草稿
```

## Skill 安装与调用

本仓库中的 Skill 位于 [`soil-carbon-academic-translator/`](soil-carbon-academic-translator/SKILL.md)。安装时复制整个目录到 Codex 个人 Skill 目录：

```powershell
Copy-Item -Recurse -Force `
  .\soil-carbon-academic-translator `
  "$env:USERPROFILE\.codex\skills\soil-carbon-academic-translator"
```

安装后可用自然语言请求，或显式调用：

```text
Use $soil-carbon-academic-translator to translate this soil-carbon abstract and produce a bilingual terminology audit.
```

Skill 默认输出完整学术中文，并支持中英对照、术语审校表和译文修订意见。细则按需读取，入口保持轻量。确定性审计脚本可比较源文和译文中的数字、单位、引文、图注定位、同位素、统计记号以及常见证据升级：

```powershell
python .\soil-carbon-academic-translator\scripts\audit_translation.py `
  .\source.txt .\translation.txt
```

## 本地复现

只需要 Python 3.10+，分析和核验脚本均使用标准库，不需要安装第三方包。

```powershell
python .\scripts\analyze.py
python -m unittest discover -s .\tests -v
python .\scripts\verify_dois.py --output .\docs\data\verification.json
```

`analyze.py` 会重新生成：

- `docs/data/analysis.json` 与浏览器数据文件；
- `docs/data/papers.csv`；
- `docs/assets/` 下三张可访问 SVG；
- 网页上的统计与文献表数据。

本地预览静态站点：

```powershell
python -m http.server 8000 --directory .\docs
```

然后访问 `http://localhost:8000/`。

## 分析与方法边界

分析单位是 DOI 唯一的文献记录，当前清单为 22 篇。项目计算：

1. 四个主题族的多标签覆盖；
2. 主题两两交叉形成的证据矩阵；
3. 综述/理论、实验/观测、模型/定量综合三类证据的时间分布。

主题与证据类型是依据题名、文章类型和范围撰写的透明教学标签，可以修订。**本项目不是系统综述、PRISMA 检索或新的生态效应量元分析**，计数只描述这 22 篇核验文献，不应外推为土壤碳领域的总体比例。仓库不复制受版权保护的摘要和全文。

## 数据来源与核验

- 书目元数据于 2026-12-18 通过 OpenAlex 按 DOI 逐条核对；
- `scripts/verify_dois.py` 通过 Crossref REST API 检查 DOI 可解析性、题名相似度与年份；
- 核验结果写入 `docs/data/verification.json` 后随站点公开；
- DOI 或标签发生变化时，应先修改 `data/papers.json`，再重新运行分析和测试。

## 公开地址与后续更新

项目已公开发布，任何人均可访问、下载和复用：

- 仓库：<https://github.com/liuwenjun6666/soil-carbon-ai4s>
- Pages：<https://liuwenjun6666.github.io/soil-carbon-ai4s/>
- v1.0.0：<https://github.com/liuwenjun6666/soil-carbon-ai4s/releases/tag/v1.0.0>
- 源码包：<https://github.com/liuwenjun6666/soil-carbon-ai4s/releases/download/v1.0.0/soil-carbon-ai4s-v1.0.0.zip>

后续修改项目后，运行测试并推送 `main`；`.github/workflows/pages.yml` 会重新生成分析输出并部署 `docs/`：

```powershell
python .\scripts\analyze.py
python -m unittest discover -s .\tests -v
git add .
git commit -m "Describe the update"
git push origin main
```

也可在仓库的 **Actions → Deploy GitHub Pages** 页面手动运行工作流。

## 许可证

代码与自写文档采用 [MIT License](LICENSE)。文献的书目元数据与 DOI 指向的论文内容仍遵循原出版方条款。
