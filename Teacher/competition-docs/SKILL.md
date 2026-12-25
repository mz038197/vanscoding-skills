---
name: competition-docs
description: 準備育秀盃的比賽文件：把學生確認過的文字和圖片變成企劃書 PDF、作品說明、海報和作品圖片，並檢查規則。學生說「我要準備育秀盃」時使用。
version: "1.1.0"
updated: "2026-12-25"
---

# 比賽文件（competition-docs）

小程式負責排版、產生檔案和檢查規則。Coding Agent 不設計版面，也不編題目和成果。

在學生專案的資料夾執行：

```
uv run .agents/skills/competition-docs/scripts/competition_docs.py init 育秀盃
uv run .agents/skills/competition-docs/scripts/competition_docs.py check 育秀盃
uv run .agents/skills/competition-docs/scripts/competition_docs.py check 育秀盃 --confirm 作品動機
uv run .agents/skills/competition-docs/scripts/competition_docs.py make 育秀盃
```

寫「比賽文件」資料夾裡的檔案以前，先讀 [references/folder-format.md](references/folder-format.md)。

- 學生看過並同意一段文字以後，才能執行 `--confirm`。
- 不讀 `比賽文件/名字檔.txt`。
