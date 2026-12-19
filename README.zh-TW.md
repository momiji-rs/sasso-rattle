# sasso-rattle

[English](README.md) · [實驗一](results/README.md) · [實驗二](results/numbers/README.md)

用 Rattle 實作、證明並量測 [sasso](https://github.com/momiji-rs/sasso) 的部分演算法。目前可執行的實驗包含選擇器判斷、未加引號的 CSS 字串輸出、source map 的 Base64-VLQ 編碼，以及 Ryū 浮點數格式化。SCSS 仍由 Rust 版 sasso 編譯以收集輸入。此專案尚無獨立的 SCSS → CSS 編譯器。

## 實驗二 · 小數捨入與單位輸出

從 sasso 的 `Number::write_css` 擷取 30,272 筆有限數值，包含無單位及單一單位的輸入。在相同的小數子集上，Ryū 加上捨入和單位輸出後，Rattle 的 expanded 格式在 `large` 省下 7.8–7.9% 時間，在 `gate` 省下 15.7–17.1%。這些數字只涵蓋數字輸出。詳見[量測方式與原始數據](results/numbers/README.md)。

[進位函式](rounding/src/lib.rt) 以小數點後的位元組為輸入。[AnTT 證明](rounding/proofs/Lib.antt) 涵蓋安全索引、終止，以及是否截斷、是否進位的決策。如果把「大於等於 5」改為「大於 5」，證明會在第 11 位為 5 時失敗。Ryū 本身、進位傳遞、刪除尾零和單位輸出仍由差異測試檢查。

數字實驗新增 184,666 次逐筆比對，合計 474,241 次。展開模式另與原始編譯過程記錄的 bytes 核對。壓縮模式重播同一批數值，以 Rust 輸出為基準。

## 執行

在支援 AVX2 的 Linux x86-64 上使用以下目錄配置。[下載與建置步驟](README.md#reproduce-the-experiment)使用固定版本的工具鏈。Rattle 是研究預覽版，請使用受信任的工具鏈和輸入。

```text
~/Projects/
├── momiji-rs/
│   ├── sasso/
│   └── sasso-rattle/
└── rattle/
    ├── antt/
    └── rattle/
        └── build/{bazel,rattle}
```

需要 GNU Make 4.3 以上、Python 3.12 以上、Git、Rust 1.100.1、Bazel 9.3.1 及已完成 bootstrap 的 [Rattle](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)。首次建置需檢查標準庫，Bazel 可能下載相依項目。之後可沿用快取。Python 腳本只用標準庫。

```sh
cd ~/Projects/momiji-rs/sasso-rattle
make test
make proof
make mutation
make layout
make bench BENCH_ARGS="--cpu 4 --rounds 6"
make bench-numbers BENCH_ARGS="--cpu 11 --rounds 6"
```

| 指令 | 內容 |
|---|---|
| `make test` | 建置兩組實驗，逐筆比對兩組真實語料與邊界輸入。預設目標。 |
| `make proof` | 單獨檢查選擇器和進位判斷的合約、證明與型別，不需要先產生語料。 |
| `make mutation` | 先確認證明成立，再分別讓暫存副本漏記百分號和錯過半數進位，確認兩項證明皆失敗。 |
| `make layout` | 列出 Rust 和 Rattle 的 AST 型別大小，單位為 bytes。 |
| `make bench` | 實驗一先跑逐筆比對，再交錯計時，寫出 `build/results.json`。預設選第一個可用 CPU、四輪 ABBA。 |
| `make bench-numbers` | 執行實驗二，將數字輸出耗時寫入 `build/numbers.json`。 |
| `make clean` | 移除本專案的 build 目錄及三份產生的原始碼，保留 Bazel 快取。 |

[本機測量紀錄](results/README.md) 收錄兩次實際執行的樣本與限制。

## 第一項證明

[selector/src/lib.rt](selector/src/lib.rt) 重新實作 sasso 的 `canonical_plain`。掃描器接受 ASCII 英數、底線、連字號、點、井號、冒號和百分號。單一空格可分隔兩段字元。空輸入、首尾空格、連續空格及其他字元一律交由完整的正規化程序處理。

| 回傳 | 呼叫端的處理 |
|---|---|
| `None` | 使用完整的 selector 正規化程序。 |
| `Some(false)` | 可走快速路徑，沒有百分號。 |
| `Some(true)` | 可走快速路徑，含百分號。 |

[AnTT 規格](selector/specs/Lib.antt) 將輸入看成位元組串列。實作從一個虛擬的前導空格開始，因此不用索引首尾字元。[迴圈不變量](selector/proofs/Invariants.antt) 要求從當下狀態掃描剩餘輸入，答案必須和從頭掃描完全相同。函式標記為 `#[total]`，在 Rattle 模型及其[信任假設](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)下，證明涵蓋終止、不 panic 及符合規格。資源耗盡仍可能中止執行。

這份證明只涵蓋位元組分類及百分號旗標。它沒有證明完整的 selector 正規化對所有通過的輸入都維持原樣，也沒有證明與 Dart Sass 等價。其餘三項函式以 Rattle 的 Rust 方言建置，沒有另寫 Sass 語義合約。

## 資料與比較方式

1. [prepare.py](tools/prepare.py) 從相鄰的 sasso Git 儲存庫讀取固定版本 `e7d331a41739d2db008e5f58fa3f92bb03ccae2a`（0.23.3）。它只在暫存副本加入紀錄程式碼，保留 `ScopedAlloc`，不會套用原儲存庫的未提交變更。可用 `SASSO_DIR` 指定另一份有此 commit 的本機儲存庫。
2. 用 expanded 加 source map 編譯 `generated/large.scss` 和 `gate/*.scss` 最外層七個檔案。保留實際呼叫次序、重複值、字串位元組長度及 f64 的原始位元。每份輸入獨立執行。
3. 產生未插樁的 `replay/src/kernels.rs` 給兩個編譯器共用。調整函式可見性、展開 Ryū 表格並略去上游單元測試。要修改擷取邏輯請編輯產生器。更新版本時也要檢查 [run.py](tools/run.py) 的輸入筆數及函式邊界。
4. [replay/src/main.rs](replay/src/main.rs) 的檢查模式為每筆輸出附上長度，避免串接後掩蓋差異。比對基準是 Rust 版 sasso 的函式回傳值。除了四項共用程式，還會把獨立的 Rattle 掃描器與 Rust 的 `canonical_plain` 比對。
5. 計時模式預先讀入資料、保留輸出容量，先暖機一次。每輪以 Rust、Rattle、Rattle、Rust 順序啟動新程序。表格顯示每次重播整批輸入的耗時中位數，計時不含讀檔和最終寫出。每個程序的輸出也須通過比對。Rust 使用 `-O`、thin LTO、單一 codegen unit 及 `panic=abort`，Rattle 使用 O3 和預設證明流程。

型別大小實驗單獨擷取 AST 定義，省略方法及 derive，僅透過參照出現的 `Fun` 使用佔位型別。數字不含堆積配置。函式重播沒有測量完整求值器、模組解析、端到端耗時或峰值 RSS。

## 授權

沿用 sasso 的 [MIT](LICENSE-MIT) 或 [Apache-2.0](LICENSE-APACHE) 雙授權。Rattle 工具鏈由外部本機 checkout 提供。
