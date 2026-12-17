# 词表出处与复核

依据教育部[《义务教育英语课程标准（2022 年版）》](https://www.moe.gov.cn/srcsite/A26/s8001/202204/W020220420582349487953.pdf)附录中的词汇表整理。下列页码均为书内印刷页码。教材的补充释义、例句和文学词汇由项目另行整理。使用范围见[版权与素材说明](../../NOTICE.md)。

| 文件 | 用途 |
| --- | --- |
| `headwords.txt` | 第 98–128 页的 1,600 个主词条，星号标记其中的 505 个小学阶段词条 |
| `primary.txt` | 独立转录的二级词表，用于逐项核对主表的星号标记和顺序 |
| `supplement.py` | 第 128–137 页的补充表，含 161 行分类词汇与 106 行不规则动词 |
| `gloss.json` | 按主词条索引的简明中文释义 |
| `national.json`、`supplement.json` | 构建脚本生成的两个索引，随仓库提供 |

转录文件每行以页码开头，词条以空格分隔，词条内的空格记为下划线。斜线和括号记录同一词条的其他形式。主表保留大小写，例如 `Miss` 与 `miss` 单独计数。

## 在仓库根目录复核

运行 `./build.sh` 时会自动核对转录稿的逐页条数、小学词目、变体、释义覆盖率及两个索引。检查使用仓库内文件，无须下载原始 PDF。

```sh
.build/venv/bin/python data/lexicon/build.py --check
```

若修改转录或补充表，先生成索引，再检查改动。

```sh
.build/venv/bin/python data/lexicon/build.py
git diff -- data/lexicon
```

## 可选的原件校验

参考 PDF 的 SHA-256 为 `59ec3971e0dbd6ca487c4e4972cbc80effaf2fd62418d07e5f62c6698fa222fb`。以下命令检查下载的 PDF 是否与转录依据的版本一致，同时执行上述索引检查。指纹确认文件版本，逐字复核仍需对照原页。

```sh
mkdir -p tmp
curl -fL https://www.moe.gov.cn/srcsite/A26/s8001/202204/W020220420582349487953.pdf -o tmp/lexicon-source.pdf
.build/venv/bin/python data/lexicon/build.py --check --source tmp/lexicon-source.pdf
```
