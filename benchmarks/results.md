# Engine results · 引擎实测

0.19.1a1 · 2026-12-14 · [Method · 方法](README.md)

Each column is a fixed pipeline for the whole group. Bold indicates the lowest count, including ties.
每列都对整组图片使用固定流程。粗体标出各组最低编辑数，包括并列。

R = Skill + Paddle retries · Skill 加 Paddle 重读。M = optional English model · 可选英文模型。

Strict counts keep punctuation and case, ignoring whitespace. The last column counts line recognition calls.
严格口径保留标点和大小写，忽略空白。最后一列为 R 的实际重读行数。

## prose-normal · 20 images · 6,852 characters

| Engine | Raw | Skill | Skill + M | R | R + M | Strict (raw / Skill / R) | Reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR | 19 | 19 | 19 | 19 | 19 | 56 / 56 / 56 | 1 |
| Tesseract.js | 17 | 17 | 17 | 17 | 17 | 35 / 35 / 35 | 0 |
| PaddleOCR | **8** | **8** | **8** | **8** | **8** | 31 / 31 / 31 | 0 |

## prose-medium · 20 images · 6,852 characters

| Engine | Raw | Skill | Skill + M | R | R + M | Strict (raw / Skill / R) | Reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR | 102 | 100 | 100 | 46 | 46 | 155 / 153 / 97 | 4 |
| Tesseract.js | 35 | 35 | 35 | 35 | 35 | 71 / 71 / 71 | 0 |
| PaddleOCR | 917 | 917 | 917 | **9** | **9** | 953 / 953 / 30 | 12 |

## prose-small · 20 images · 6,852 characters

| Engine | Raw | Skill | Skill + M | R | R + M | Strict (raw / Skill / R) | Reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR | 6,645 | 6,645 | 6,645 | 384 | 384 | 6,924 / 6,924 / 435 | 85 |
| Tesseract.js | 3,453 | 3,453 | 3,452 | 3,314 | 3,313 | 3,667 / 3,667 / 3,525 | 4 |
| PaddleOCR | 1,897 | 1,896 | 1,895 | 36 | **35** | 1,996 / 1,995 / 75 | 25 |

## prose-resized · 20 images · 6,852 characters

| Engine | Raw | Skill | Skill + M | R | R + M | Strict (raw / Skill / R) | Reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR | 2,054 | 2,054 | 2,054 | 1,802 | 1,802 | 2,286 / 2,286 / 2,004 | 13 |
| Tesseract.js | 129 | 128 | 124 | 128 | 124 | 173 / 172 / 172 | 0 |
| PaddleOCR | **21** | **21** | **21** | **21** | **21** | 54 / 54 / 54 | 0 |

## code-small · 12 images · 2,308 characters

| Engine | Raw | Skill | Skill + M | R | R + M | Strict (raw / Skill / R) | Reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR | 2,242 | 2,242 | 2,242 | 824 | 824 | 2,768 / 2,768 / 1,093 | 60 |
| Tesseract.js | 1,529 | 1,529 | 1,529 | 1,399 | 1,399 | 2,031 / 2,031 / 1,880 | 16 |
| PaddleOCR | 516 | 172 | 172 | **61** | **61** | 706 / 259 / 128 | 9 |

## code-normal · 12 images · 2,308 characters

| Engine | Raw | Skill | Skill + M | R | R + M | Strict (raw / Skill / R) | Reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows OCR | 451 | 140 | 140 | 59 | 59 | 657 / 298 / 167 | 27 |
| Tesseract.js | 19 | 19 | 19 | 19 | 19 | 95 / 95 / 95 | 0 |
| PaddleOCR | **1** | **1** | **1** | **1** | **1** | 21 / 22 / 22 | 3 |
