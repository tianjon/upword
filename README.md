# Upword · 漫画英语时态

用 16 个经典故事讲解 8 种英语时态。每章从四格漫画与英汉对白开始，用时间轴和例句解释动词形式，再回到原著选段与练习。适合小学高年级至初中阶段的英语学习者。

[下载离线套装](https://github.com/tianjon/upword/releases/latest/download/Comic-Tenses-Suite.zip)　·　[分册 PDF 与校验文件](https://github.com/tianjon/upword/releases/latest)　·　[版权与素材说明](NOTICE.md)

<p align="center">
  <a href="docs/contents.png"><img src="docs/contents.png" width="32%" alt="使用指南第 2 页，四幕十六章章节索引"></a>
  <a href="docs/story.png"><img src="docs/story.png" width="32%" alt="第 7 章故事页，爱丽丝看见白兔"></a>
  <a href="docs/grammar.png"><img src="docs/grammar.png" width="32%" alt="第 7 章语法页，过去进行时与一般过去时"></a>
</p>

从左至右为章节索引、第 7 章《白兔突然跑过的时候》的故事页与语法页。点击图片可查看原尺寸。

## 阅读与打印

解压离线套装，打开 `START.html`。保留解压后的目录结构，首页即可直达每一章和每一本 PDF。只读互动版时也可以单独打开 `Comic-Tenses.html`。

互动版支持逐句翻译、单词点查、跨章例句、跟读和拼写练习。朗读使用设备已安装的本地英语语音。学习进度保存在当前浏览器，跟读录音在切换章节或关闭页面后清除。

| 分册 | 页数 | 内容 |
| --- | ---: | --- |
| [00　使用指南](https://github.com/tianjon/upword/releases/latest/download/00-Start-Guide.pdf) | 2 | 分册说明、章节索引和对应页码 |
| [01　故事与语法](https://github.com/tianjon/upword/releases/latest/download/01-Comic-Tenses-Storybook.pdf) | 36 | 四幕十六章、原著选段、八种时态速查 |
| [02　练习册](https://github.com/tianjon/upword/releases/latest/download/02-Comic-Tenses-Workbook.pdf) | 21 | 起始测试、208 道分章练习、综合练习与错句改写 |
| [03　词汇手册](https://github.com/tianjon/upword/releases/latest/download/03-Comic-Tenses-Vocabulary.pdf) | 20 | 分章词表、音标、例句、常用短语与不规则动词 |
| [04　答案与解析](https://github.com/tianjon/upword/releases/latest/download/04-Comic-Tenses-Answer-Key.pdf) | 10 | 测试答案、逐题解析和口语示例 |

五册共 89 页，均为 A4 纵向。《故事与语法》建议双面打印、沿长边翻页，保留封面与阅读方法页，让每章的故事与语法左右相对。

## 从源码构建

需要 Bash、Git、[uv](https://docs.astral.sh/uv/getting-started/installation/) 和带 npm 的 [Node.js](https://nodejs.org/)。推荐使用 [`.nvmrc`](.nvmrc) 中的 Node.js 版本。脚本适用于 macOS 或 Linux 的 Bash 环境。

```sh
git clone https://github.com/tianjon/upword.git
cd upword
./build.sh
```

首次运行需联网。脚本根据 [`.python-version`](.python-version) 和 [`uv.lock`](uv.lock) 准备隔离的 Python 环境，按 [`package-lock.json`](package-lock.json) 安装 Playwright 和匹配的 Chromium 无头浏览器。插画、词表和排版字体均随仓库提供。无需配置系统 Chrome、API 密钥或素材路径。

若 Linux 提示缺少浏览器系统库，可在已安装项目依赖后，按 [Playwright 系统依赖说明](https://playwright.dev/docs/browsers#install-system-dependencies)运行 `./node_modules/.bin/playwright install-deps chromium`，再重新构建。

构建通过后，`output/` 中包含阅读入口、互动版、教材数据 `Comic-Tenses.json`、五份 `pdf/` 分册、`preview/` 样张、版权文件、`Comic-Tenses-Suite.zip` 和 `SHA256SUMS`。生成目录由 Git 忽略。

## 重复构建与校验

依赖已安装且锁文件未变时，可直接离线重建。

```sh
./build.sh --offline
```

要验证可重复性，在两个全新的临时目录中分别构建并逐文件比对 SHA-256。

```sh
./build.sh --offline --check-reproducible
(cd output && shasum -a 256 -c SHA256SUMS)
```

Linux 也可使用 `(cd output && sha256sum -c SHA256SUMS)`。每次构建都会核对词表索引、章节与题目，在 8 种视口宽度下检查离线阅读器，并验证 PDF 的页数、嵌入字体、目录书签、跳转链接和 ZIP 内容。校验通过后才更新成品。

字节一致性以相同源码、操作系统、处理器架构和依赖版本为前提。跨平台的字体渲染与压缩结果可能不同。更新依赖或切换锁文件后，请先重新运行 `./build.sh`。

## 编辑与维护

| 路径 | 用途 |
| --- | --- |
| [data/comic-tenses](data/comic-tenses/) | 章节、对白、原著选段、语法、分章习题和文学词汇 |
| [data/lexicon](data/lexicon/README.md) | 课标词表的出处、转录、释义和复核方法 |
| [assets/comic-tenses](assets/comic-tenses/) · [assets/fonts](assets/fonts/) | 插画和字体原文件 |
| [scripts/comic_reader.html](scripts/comic_reader.html) · [scripts/start.html](scripts/start.html) | 互动阅读器与离线目录模板 |
| [scripts/build_pdfs.py](scripts/build_pdfs.py) · [scripts/print.css](scripts/print.css) | A4 排版、书签和页内链接 |
| [scripts/build.py](scripts/build.py) · [scripts/package.py](scripts/package.py) | 构建、测试、预览和打包 |

## 许可

程序代码采用 [MIT 许可证](LICENSE)。课文、译文、练习、插画、词表和样张的使用范围见 [NOTICE.md](NOTICE.md)。第三方字体分别保留其 SIL Open Font License 1.1 及版权声明。离线套装附有这些许可文件。
