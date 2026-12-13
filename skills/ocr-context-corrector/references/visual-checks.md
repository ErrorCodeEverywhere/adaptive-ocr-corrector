# Visual checks

Choose checks that fit the script and typeface. These examples suggest where to look. They are unsafe as global substitutions.

| Observed text | Evidence | Decision |
| --- | --- | --- |
| `The rnodem is offline.` | The paragraph is about a router. The two strokes of `rn` can resemble `m`. | Infer `The modem is offline.` in correction mode. |
| `系纟充设置` | In a settings menu, the two pieces occupy one character position. | Read `系统设置`. In a lesson on radicals, preserve separate components. |
| `木几器` | The crop shows the left and right halves of one glyph. | Read `机器`. Check the actual radical before joining. |
| `请保存文档` | Clear source text. | Keep it, even if another phrase sounds more natural. |
| `25oC` | Only a temperature heading is available. | Offer `25°C` for review. If the image shows a raised ring, correct it. Keep a matching product ID unchanged. |
| `10-3` | A superscript may have been flattened. | Inspect the baseline. Preserve the raw text when subtraction and an exponent both fit. |
| `Α12` and `A12` | Greek alpha and Latin A can look identical. | Preserve the observed code points. A script rule may narrow a lookup, but the shapes alone cannot distinguish them. |

For joined Latin letters check `rn/m`, `cl/d` and `vv/w`. For Han characters compare radicals and stroke endings, as in `未/末` or `己/已/巳`. Keep regional forms and historical spelling. A similar sound alone gives no reason to edit.

For a word split across lines, inspect the next line in the same column. In flowing text, rejoin a wrap only if the source or another occurrence establishes the intended word. Preserve real hyphens in identifiers. In vertical text, establish column order before joining. For bidirectional text, compare visual placement with logical character order and keep digits within their field.

Keep decimal separators, minus signs, subscripts, diacritics and combining marks intact. If normalization helps search, apply it to a separate lookup key and retain the original string. Treat any collision as unresolved.
