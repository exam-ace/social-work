# social-work

社工登科（Ace the exam）網站：https://exam-ace.github.io/social-work/

## 本機建站

網站程式與模板放在 tools，題庫、教材及分類程式由私人 SW 提供。建站須使用同一版本的 SW/LLM/scripts 與 SW/LLM/config，科目及法規目錄由兩端共用。網站規範由 Site/sw 維護。公開儲存庫本身無法獨立建站。請勿將題庫、虛擬環境或私人設定加入此儲存庫。

本機使用 Python 3.15 與 Markdown 3.11.4。首次建立共用環境時執行下列指令。既有環境只需啟用。

```sh
python3 -m venv "$HOME/Documents/GitHub/.venvs/social-work"
source "$HOME/Documents/GitHub/.venvs/social-work/bin/activate"
python3 -m pip install "Markdown==3.11.4"
```

每次開啟新終端機先啟用同一環境。僅在網站輸入變更時，從本庫根目錄執行以下指令。先將範例路徑換成實際 SW 根目錄。

```sh
source "$HOME/Documents/GitHub/.venvs/social-work/bin/activate"
python3 -B tools/build_site.py --sw "/path/to/SW"
```

來源依序採用 `--sw`、環境變數 `SW_VAULT`、本機預設位置。明確指定的來源無效時停止。未指定輸出目錄會覆寫本庫的 HTML。可在腳本名稱後加上獨立輸出目錄，例如 `python3 -B tools/build_site.py "$out" --sw "$vault"`，其中 out 與 vault 必須事先指定為不同的有效路徑。

題庫異動由 SW 的重建流程呼叫本站一次。SW_REVIEW 指向本站根目錄。頁面產生後仍須另行驗證及發布。純文件異動無須建站。
