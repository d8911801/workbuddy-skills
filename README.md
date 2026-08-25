# WorkBuddy Skills

Shared WorkBuddy/Codex skills for cross-agent use.

## Install

Copy the selected skill folder into `~/.codex/skills/` on the target computer, then restart the Agent. Keep each skill in its own folder; do not copy the repository's catalog files into the skills directory.

The current local-to-cloud inventory, source mapping, and portability boundary are documented in [SKILLS_CATALOG.md](SKILLS_CATALOG.md).

The synchronized copies use portable placeholders such as `<USER_HOME>` and `<LOCAL_RESEARCH_ROOT>` where the source skill referred to one computer's private path. Replace those placeholders locally when a workflow genuinely needs a machine-specific directory.

## Available Skills

### 書稿引文與腳註綜合核查

用於搜尋書稿傳世文獻引文來源，核對原文、篇章、版本與頁碼，並依指定格式撰寫完整腳註；同時區分出土文獻與傳世文獻，避免誤把上博楚簡文本當作漢籍來源。安裝時，將此資料夾放入 `~/.codex/skills/書稿引文與腳註綜合核查/`。

### academic-manuscript-collaboration-workflow

Academic manuscript collaboration workflow for Word review drafts, tracked revisions, comment replies, source-based scholarly revision, and protecting user edits. Place the folder into `~/.codex/skills/academic-manuscript-collaboration-workflow/` to install.

### 學生論文整合入專書初稿

用於把學生畢業論文與其開題報告、問題研究表、教師批註、既有著作觀點整合為可納入專書初稿的工作流。Place the folder into `~/.codex/skills/學生論文整合入專書初稿/` to install.

### 期刊摘要與PDF工作流

用於處理年度期刊論文 Excel 清單，補齊正式摘要、來源網址、公開 PDF、年度 manifest 與交付報告。Place the folder into `~/.codex/skills/期刊摘要與PDF工作流/` to install.

### qwen-manuscript-to-word

Prepare a fixed SOP for cloud Qwen manuscript polishing, then turn Qwen's pure-text Markdown output into independent Word drafts or tracked-revision Word files with real footnotes. Place the folder into `~/.codex/skills/qwen-manuscript-to-word/` to install.

### research-sync

Academic literature search and sync workflow. Place the folder into `~/.codex/skills/research-sync/` to install.

### 畢業論文答辯提問

用於閱讀單篇畢業論文或學位論文，整理基本理解、主要問題與三道現場答辯提問；其中至少一題用來核實學生是否真正讀過並使用其所引現代研究成果。Place the folder into `~/.codex/skills/畢業論文答辯提問/` to install.

### 畢業論文格式審查

用於審查中文本科畢業論文格式，尤其是漢江師範學院及相近院校的格式要求。Place the folder into `~/.codex/skills/畢業論文格式審查/` to install.

### 台灣現代訓詁名家補充

用於《中國訓詁學大辭典（先秦至今）》台灣「現代訓詁名家」補充任務。Place the folder into `~/.codex/skills/台灣現代訓詁名家補充/` to install.

### windows-ocr-book-workflow

Use for Windows-native OCR, split, verify, and archive work on Chinese PDF books. Place the folder into `~/.codex/skills/windows-ocr-book-workflow/` to install.

### 我的文體潤稿

用於依使用者近年親自定稿的「我的文體」進行潤稿、改寫、語氣校準與書稿口徑統一。Place the folder into `~/.codex/skills/我的文體潤稿/` to install.

### 研究史寫作

用於起草、改寫或壓縮中文學術書稿中的研究史段落，並讓研究史服務正文與結論。Place the folder into `~/.codex/skills/研究史寫作/` to install.

