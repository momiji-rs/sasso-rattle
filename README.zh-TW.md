# sasso-rattle

[English](README.md) · [實驗一](results/README.md) · [實驗二](results/numbers/README.md) · [實驗三](results/parser/README.md) · [實驗四](results/eval/README.md) · [實驗五](results/runtime/README.md) · [實驗六](results/vm/README.md) · [實驗七](results/builtins/README.md) · [實驗八](results/incremental/README.md) · [實驗九](results/rules/README.md) · [實驗十](results/modules/README.md) · [實驗十一](results/templates/README.md) · [實驗十二](results/values/README.md) · [實驗十三](results/aot/README.md) · [實驗十四](results/functions/README.md) · [實驗十五](results/output/README.md) · [實驗十六](results/extend/README.md) · [實驗十七](results/storage/README.md) · [實驗十八](results/partial/README.md) · [實驗十九](results/intrinsic/README.md) · [實驗二十](results/bindings/README.md) · [實驗二十一](results/audit/README.md) · [實驗二十二](results/reuse/README.md) · [實驗二十三](results/early/README.md) · [實驗二十四](results/fusion/README.md) · [實驗二十五](results/dispatch/README.md) · [實驗二十六](results/dimensions/README.md) · [實驗二十七](results/hotspots/README.md) · [實驗二十八](results/lists/README.md) · [實驗二十九](results/plans/README.md) · [實驗三十](results/pathmemo/README.md) · [實驗三十一](results/dependencies/README.md) · [實驗三十二](results/profile32/README.md) · [實驗三十三](results/licm/README.md) · [實驗三十四](results/shades/README.md) · [實驗三十五](results/contrast/README.md) · [實驗三十六](results/scan/README.md) · [實驗三十七](results/tailguard/README.md) · [實驗三十八](results/profile38/README.md) · [實驗三十九](results/segments/README.md) · [實驗四十](results/finish/README.md) · [實驗四十一](results/arguments/README.md) · [實驗四十二](results/splice/README.md) · [實驗四十三](results/utility/README.md) · [實驗四十四](results/leaf/README.md) · [實驗四十五](results/prune/README.md) · [實驗四十六](results/profile46/README.md) · [實驗四十七](results/coverage/README.md) · [實驗四十八](results/reads/README.md) · [實驗四十九](results/callcost/README.md) · [實驗五十](results/writeidx/README.md) · [實驗五十一](results/passargs/README.md) · [實驗五十二](results/chains/README.md) · [實驗五十三](results/truth/README.md) · [實驗五十四](results/branch/README.md) · [實驗五十五](results/units/README.md) · [實驗五十六](results/chroma/README.md) · [實驗五十七](results/adaptive/README.md)

本專案用 Rust 和 [Rattle](https://github.com/anthropics/rattle) 建置 [sasso](https://github.com/momiji-rs/sasso) 的 SCSS 解析器與求值器，比較解析、求值及完整編譯速度與 AST 記憶體用量，也重播編譯器內部函式的真實輸入。三項形式化證明涵蓋選擇器判斷、小數進位決策與原始碼行列更新。需要把 SCSS 編譯為 CSS 時，請使用 [sasso](https://github.com/momiji-rs/sasso)。

## 實驗五十七 · 什麼時候才值得擴大快取？

先保留四筆結果，觀察到重複輸入才擴表。這保留了第五十六輪 Pairs 在 Bootstrap 的全部 183 次命中。面對 256 種不同的顏色，More 相對 Loops 額外請求的配置量從 **23.04% 降至 0.26%**。擴充至字串和顏色回傳值後，Bulma 的亮度判斷也命中 53 次。

代價出現在重複呼叫相隔較遠的情況。16 色輪替時，多記住 64 筆指紋讓命中次數從 0 回升到 228 次，仍少於 Pairs 的 240 次。69 色依序輪替時，這個策略一次也沒命中。互動圖表可切換 12 種實測色盤大小。

[量測結果與限制](results/adaptive/README.md) · [互動比較，下載後開啟](results/adaptive/adaptive.html)

## 實驗五十六 · 函式被重新定義後，還能重用顏色運算嗎？

Bootstrap 匯入 RFS 後，`divide()` 的綁定改變了。清除舊結果並重新檢查相依性後，單色快取命中 238 次。進一步快取雙色函式，相對第五十五輪的 Loops，少了 15,618 次表達式求值。Bootstrap 長測的指令數減少 **6.725%**，兩顆 CPU 的加速比分別為 **1.072× 和 1.062×**。

重複使用兩組色彩的專項測試達 9.31～9.35×。遇到 256 種不同顏色時，指令數增加 3.165%。Bulma 沒有命中。一般建置有兩個深層遞迴案例的錯誤欄位改變，計時建置與 Loops 一致。

[量測結果與限制](results/chroma/README.md) · [互動比較，下載後開啟](results/chroma/chroma.html)

## 實驗五十五 · 帶單位的除法花了多少時間？

Bootstrap 的 1,766 次 `divide()` 呼叫中，第五十二輪的 Joined 已能直接執行其中 1,707 次。讓另外 57 次帶單位的迴圈沿用原生運算後，`eval_expr` 呼叫減少 43,225 次。兩顆 CPU 長測都省下 **8.70% 的使用者態指令**，實際耗時的加速比分別為 1.026× 和 1.004×。

兩層快取把指令節省幅度推到 8.89%，但在 10,000 組不同輸入上多用 4.59% 的指令。一般建置有四個深層遞迴案例的錯誤欄位提早，計時建置與 Joined 一致。兩個框架都尚未達到相對原版 sasso 的 10 倍加速。

[量測結果與限制](results/units/README.md) · [互動比較，下載後開啟](results/units/units.html)

## 實驗五十四 · 比較運算能直接回傳布林值嗎？

Bootstrap 有 2,061 次變數與字串模板的相等比較，右側全是空字串。辨識這種寫法還能涵蓋 6 次不等比較。合併版的 22,861 次二元條件比較中，有 **20,001 次**能直接走捷徑。

讓比較直接回傳布林值、短路時跳到右側，並辨識空字串後，與實驗五十二相比，Bootstrap 完整編譯的指令數減少 **1.285%**，Bulma 減少 **0.161%**。Bootstrap 兩組長批次的實際耗時都增加。四個版本的兩種建置及兩種輸出格式都在 13,841 個 SCSS 案例上與基準一致。

[量測結果與限制](results/branch/README.md) · [互動比較，下載後開啟](results/branch/branch.html)

## 實驗五十三 · 判斷真假需要建立 Sass 值嗎？

Bootstrap 的 **6,022 次**短路運算都只需要真假值，其中 2,035 次藏在括號裡。直接判斷條件後，完整編譯少了 6,723 次值複製和 23,239 次一般求值呼叫，指令數卻比實驗五十二的合併版多了 **0.028%**。

巢狀條件迴圈省下 20.66% 的指令。另一組測例只在需要回傳左側變數時才複製它，額外省下 10.94% 的指令。Bootstrap 和 Bulma 都沒用到這條額外路徑。

[量測結果與限制](results/truth/README.md) · [互動比較，下載後開啟](results/truth/truth.html)

## 實驗五十二 · 兩項優化能累加嗎？

合併 map 重用和參數借用後，與實驗四十八相比，Bulma 每次編譯展開格式的 CSS 少申請 **2,590,046 位元組**，CPU 指令數減少 **3.43%**。八組測例在兩種格式下省下的配置量都剛好等於兩項優化各自節省的總和，實際耗時改善則因 CPU 而異。

函式返回後沿用呼叫端的變數位置，讓 Bootstrap 逐層查找並找到區域變數的次數減少 44.7%，但只再省下 **0.09%** 的指令。進入作用域、參數綁定和離開作用域合計約占取樣週期的 2%，運算式求值約占 26%。

[量測結果與限制](results/chains/README.md) · [互動比較，下載後開啟](results/chains/chains.html)

## 實驗五十一 · 函式和 mixin 呼叫為何會複製字串？

Bulma 有 17,160 次直接呼叫，只有 842 次需要建立完整作用域。輔助函式改用借來的參數後，兩個呼叫階段的字串值複製從 53,198 次降到 17,474 次，完整編譯少了 1,155,926 位元組的配置請求。再從模組直接讀取字串，這兩個階段的字串值複製就降到 **0 次**，完整編譯指令數減少 **2.32%**。

單純借用參數的版本在 Bulma 兩次長批次測試中都較快。模組直讀版的耗時改善不一致。兩個計時版本在 13,841 個 SCSS 案例的兩種格式都與實驗四十八一致。一般建置的模組直讀版有四個深層巢狀案例的錯誤欄位移動。

[量測結果與限制](results/passargs/README.md) · [互動比較，下載後開啟](results/passargs/passargs.html)

## 實驗五十 · 大型 map 的連續寫入能快多少？

重用區域 map，讓舊的弱引用失效，再沿用讀取時建立的字串鍵索引。與實驗四十八的 `cold` 版相比，連續寫入 512 個鍵的短批次完整編譯快了 **27.45～30.40 倍**，1,024 個鍵快了 **48.72～56.37 倍**。單看索引帶來的加速，兩組分別是 4.67～5.19 倍與 9.16～9.51 倍。

這些測試主要在寫入 map。Bulma 的 map 沒有觸發索引，解除弱引用讓內建函式的字串複製從 44,535 次降到 6,921 次，完整編譯指令數減少約 2%。Bootstrap 沒有呼叫 `map.set`。兩個計時版本在 13,841 個 SCSS 案例的兩種格式下都與基準一致。一般建置的索引版有四個深層巢狀案例的錯誤欄位移動。

[量測結果與限制](results/writeidx/README.md) · [互動比較，下載後開啟](results/writeidx/writeidx.html)

## 實驗四十九 · 誰複製了 Bulma 的 map？

Bulma 在內建函式裡複製字串值 44,535 次，光是 `map.set` 就占了 37,677 次。等參數求值完成後，確認區域變數仍持有同一份 map，且沒有其他讀者，再重用它。這讓 1,509 次呼叫中的 **1,047 次**能直接更新，完整編譯的指令數減少 **1.83%**。

連續寫入 512 個鍵的壓力測試快了 **5.43～6.55 倍**。Bulma 短批次約快 5%，長批次反而慢了約 2%～5%，因此保留實驗四十八的 `cold` 版作基準。兩個計時版本在 13,841 個 SCSS 案例的兩種輸出格式都與基準一致。

[量測結果與弱引用實驗](results/callcost/README.md) · [互動比較，下載後開啟](results/callcost/callcost.html)

## 實驗四十八 · 讀取 Sass 變數的成本

Bootstrap 每次完整編譯有 107,434 次成功的變數讀取，其中 46,069 次來自已借用運算元的數值運算。讀取變數時直接取出斜線除法的商，並把少見的清理工作移出常用路徑後，相較實驗四十七合併版，Bootstrap 的指令數減少 **0.48%**，Bulma 減少 **0.47%**。

再讓插值直接讀取字串，兩者的指令數降幅增至 **0.78%** 和 **0.62%**，但 Bulma 的兩次長批次測試都變慢了。建議下一輪以只改斜線處理的 `cold` 版為基準。三版在 13,841 個 SCSS 案例的兩種輸出格式中均與前一輪一致。

[量測結果與限制](results/reads/README.md) · [互動比較，下載後開啟](results/reads/reads.html)

## 實驗四十七 · 選擇器比較可以省掉多少複製？

直接借用選擇器組件和偽類名稱後，重度 `@extend` 的完整編譯配置次數減少 **27.85%**，使用者模式指令數減少 **10.85–10.87%**。長批次的 16 次配對中，CPU 週期都比實驗四十五少。

Bulma 的配置次數減少 **9.19%**，指令數減少 **1.94%**。Bootstrap 的指令數只減少 **0.04%**。僅借用組件的版本在 13,841 個 SCSS 案例中與實驗四十五一致。再借用偽類名稱後，一般版有四個深層巢狀案例的堆疊溢位位置改變，計時版則完全一致。

[量測結果與限制](results/coverage/README.md) · [互動比較，下載後開啟](results/coverage/comparison.html)

## 實驗四十六 · 距離完整編譯快十倍還有多遠？

在兩顆邏輯 CPU 上重測，原版 sasso 與實驗四十五的使用者模式 CPU 週期數之比，Bootstrap 為 **2.31–2.34 倍**，Bulma 為 **4.80–5.19 倍**。相較實驗三十七，兩者的指令數分別減少 **10.48%** 和 **7.83%**。本輪只新增量測工具。

若求值器再快十倍，其他成本不變，模型估計 Bootstrap 的完整編譯可達原版的 **7.59–7.72 倍**。Bulma 裁剪選擇器時有 7,633 次重複的權重計算，但整個擴展階段的權重計算合計只占完整編譯週期約 0.6%。判斷選擇器涵蓋關係時產生的 25,031 次配置更值得研究。

[量測結果與限制](results/profile46/README.md) · [互動報表，下載後開啟](results/profile46/model.html)

## 實驗四十五 · 哪些選擇器組合可以省下來？

密集使用 `@extend` 的案例有 721 次選擇器處理，其中 498 次可以直接替換。加上提前略過無關目標、逐組產生其餘候選後，相較實驗四十四，完整編譯的配置次數減少 **28.28%**，指令數減少 **14.44%**，長批次編譯速度達前一版的 **1.19–1.27 倍**。

Bootstrap 和 Bulma 的指令數各減少約 0.55%，耗時受主機負載影響。累計先前的優化，原版 sasso 與本版的使用者模式 CPU 週期數之比，Bootstrap 為 **2.36–2.41 倍**，Bulma 為 **4.76–4.83 倍**。一般版有兩個深層巢狀案例的堆疊溢位位置改變，計時版與前一輪一致。

[量測與限制](results/prune/README.md) · [選擇器組合](prune/paths.rs) · [順序與上限測試](prune/checks.rs)

## 實驗四十四 · 單一規則能省掉哪些中間步驟？

直接傳遞完成的區塊、簡化單一 class 選擇器的解析，並把三個字串直接寫入選擇器後，Bootstrap 相較實驗四十三**少了 4.94% 的配置次數和 2.76% 的指令**。Font Awesome 的配置次數減少 10.96%，指令減少 7.85%。產生 2,048 個 class 的字串串接測試加速約兩倍，長批次的 20 組配對都比較快。

累計先前的優化，Bootstrap 編譯速度達原版 sasso 的 **2.50–2.54 倍**，Bulma 達 **4.77–5.01 倍**。Bulma 在本輪的耗時變化方向不一致，密集使用 `@extend` 的案例也沒有明顯加速。

[量測與限制](results/leaf/README.md) · [規則處理](leaf/direct.rs) · [分組測試](leaf/groups.scss)

## 實驗四十三 · Sass 迴圈裡哪些工作只需做一次？

Bootstrap 的 `generate-utility` 會逐列重複查同一張表。重用查表結果並略過不會改變字串的賦值後，表達式求值次數從 **188,344 降到 163,299**。與實驗四十二相比，Bootstrap 展開格式的指令數減少 **5.1%**，四個版本一起比較時，完整編譯速度達前一版的 **1.02–1.05 倍**。單獨編譯 Utilities API 則達 **1.14–1.15 倍**。

長批次測試中，累計先前的優化，Bootstrap 的編譯速度達原版 sasso 的 **2.27–2.46 倍**，Bulma 達 **4.78–4.79 倍**。Bulma 和 Font Awesome 都沒有符合條件的迴圈。Font Awesome 在長批次對照中仍偏慢，這項優化仍在實驗階段。

[量測與限制](results/utility/README.md) · [迴圈執行計畫](utility/plan.rs) · [執行中更換資料的測試](utility/work.scss)

## 實驗四十二 · 字串插值能省下中間字串嗎？

重用原字串、回收 CSS 緩衝區，並將內層範本直接寫進外層結果後，Bulma 比實驗四十一的位置引數版本**少了 10.18% 的配置次數和 2.06% 的指令**。單一字串插值的長批次測試加速 **1.23 倍**，20 組配對裡有 19 組更快。

第一組測量中，Bulma 展開格式在兩顆 CPU 上都比較慢，長批次的結果也不一致。累計先前的優化，Bulma 的編譯速度達原版 sasso 的 **4.53–4.73 倍**，Bootstrap 達 **2.14–2.40 倍**。

[量測與限制](results/splice/README.md) · [共用字串](splice/shared.rs) · [巢狀範本](splice/append.rs)

## 實驗四十一 · 函式引數能省下多少工作？

Bootstrap 與 Bulma 進入引數收集流程的呼叫中，超過 98% 只有位置引數。簡化這條路徑後，相較實驗三十九，完整編譯的指令數在 **Bootstrap 減少 0.50%，Bulma 減少 0.55%**。把變數與常值的捷徑擴大到所有表達式，反而在 112 組配對裡都增加了指令數。

回收小型緩衝區讓 Bootstrap 引數收集階段的配置次數減少 **83.05%**，整次編譯減少 3.72%。高負載下的耗時波動很大，下一輪先以只簡化位置引數的版本為基準。

[量測與限制](results/arguments/README.md) · [引數求值](arguments/leaves.rs) · [緩衝區實驗](tools/arguments_scratch.py)

## 實驗四十 · 能省下重建選擇器的成本嗎？

Bootstrap 和 Bulma 在延伸規則最後的篩選階段，每個選擇器都能直接保留或丟棄。再讓 `selector.parse()` 直接建立清單後，純解析對照組比實驗三十九**少了 12.18% 的配置次數和 3.10% 的指令**。與引入共用儲存前相比，指令數也減少了 1.86%。

完整編譯的指令數在 Bootstrap 只減少 0.13%，Bulma 減少 0.17%。共用主機負載很高，Bootstrap 展開格式在兩顆 CPU 上都更慢。這個版本先保留給選擇器實驗，下一步值得追蹤函式引數的求值成本。

[量測與限制](results/finish/README.md) · [延伸規則篩選](finish/filter.rs) · [直接建立清單](finish/parts.rs)

## 實驗三十九 · 建好的選擇器能共用儲存空間嗎？

用 `Rc<Vec<T>>` 共用兩層選擇器序列後，`@extend` 階段的記憶體配置次數在 **Bulma 減少 40.34%**，在 **Bootstrap 減少 33.04%**。相較實驗三十七，大量使用延伸規則的樣本加速 **1.33–1.37 倍**，24 組配對中有 23 組更快。只做解析的對照組沒有複製序列，反而多用了 1.28% 的指令。

兩個框架的改善較小。完整編譯的指令數在 Bulma 減少 3.55%，在 Bootstrap 減少 1.53%。累計先前的優化，輸出展開格式 CSS 時，Bulma 的速度達原版 sasso 的 **4.50–4.57 倍**，Bootstrap 為 **2.18–2.19 倍**。共用主機負載高，實際耗時有波動。

[量測與限制](results/segments/README.md) · [Rust 實作](segments/segment.rs) · [選擇器測試矩陣](tools/segments_maps.py)

## 實驗三十八 · 加速迴圈後，CPU 時間花在哪裡？

相較實驗三十，Bulma 省下 **19.96% 的使用者態指令**和 **11.77–14.86% 的 CPU 週期**。實驗三十七中，Bulma 的 `@extend` 占整次編譯週期的 16.4–16.7%，已超過表達式求值的 11.6–12.0%。Bootstrap 仍有 28.8–29.6% 用在表達式求值。

將 `@extend` 再拆開量測，產生與合併選擇器占 Bulma 整次編譯週期的 **8.4%**，Bootstrap 約 **5.7–5.8%**。下一步值得追蹤這些函式建立了多少不必保留的中間結果。

[量測與限制](results/profile38/README.md) · [離線互動報告](results/profile38/model.html) · [延伸規則分析工具](tools/profile38_extend.py)

## 實驗三十七 · 何時能停止重複查詢同一個鍵？

Bulma 找不到合適配色時，會用另一段迴圈補上預設值。只要確認後面的迭代都不會執行條件分支，就能提早結束。這次省下 **9,261 次迭代中的 9,180 次**，完整編譯比實驗三十六少用 **4.64% 的使用者態指令**。在同一執行檔切換最佳化，長批次配對加速中位數為 **1.018–1.021 倍**。

這相當於手動移除該迴圈可省指令的 **97.53%**。鍵值一開始就存在的合成樣本比實驗三十六快 10.52–10.56 倍。Bulma 完整編譯相較原版 sasso 的累計加速為 4.30–4.83 倍。

[量測與限制](results/tailguard/README.md) · [Rust 實作](tailguard/plan.rs) · [修改原始碼的對照實驗](tools/tailguard_control.py)

## 實驗三十六 · 能在寫入迴圈變數前先篩選配色嗎？

Bulma 的 9,261 組配色中，有 9,122 組可直接計算對比度。當中 7,523 組未達門檻，省下 **45,138 次區域變數寫入**。重用前景色、通道與分數後，相較實驗三十五，完整編譯的使用者態指令減少 **11.47%**。

長批次的 40 組配對中有 34 組更快，兩顆 CPU 的配對加速中位數分別為 **1.106 倍和 1.091 倍**。短批次的五種模式交錯量測則變慢。相較原版 sasso，歷次實驗合併後在 Bulma 達到 **4.30–4.54 倍**。Bootstrap 和 Font Awesome 沒有符合條件的迴圈。

[量測與限制](results/scan/README.md) · [Rust 實作](scan/plan.rs) · [交叉測試](tools/scan_matrix.py)

## 實驗三十五 · 相鄰的兩個 Sass 條件式能共用多少運算？

將對比度計算和門檻判斷合併後，Bulma 少了 **41,454 次表達式求值**和 **9,261 次作用域建立**。在同一執行檔開啟這項最佳化，指令減少 2.23%，兩顆 CPU 的耗時比分別為 0.997 和 1.021 倍。

搭配顏色重用後，相較實驗三十，完整編譯的使用者態指令減少 **5.205%**，CPU 週期減少 4.34–4.54%。合成迴圈每輪都不符合條件時，額外指令達 19.13%。第一次失敗就停用可將額外成本降至 0.90%，但也會錯過後續符合條件的迭代。

[量測與限制](results/contrast/README.md) · [Rust 實作](contrast/plan.rs) · [交叉測試](tools/contrast_matrix.py)

## 實驗三十四 · Bulma 重複建立了多少次前景色？

Bulma 的 9,261 次前景色 HSL 呼叫只有 **147 組不同輸入**，64 筆快取命中 8,834 次。再加上色彩通道重用與函式結果快取的快速查詢，相較實驗三十，整次編譯少了 **3.015% 的使用者態指令**，尖峰記憶體下降 **1.76 MiB**。兩顆 CPU 的耗時一快一慢。

65 色輪替時，快取一次都沒命中。重播 Bulma 的呼叫順序後，改用同容量的 LRU 也只能多命中 8 次。

[量測與限制](results/shades/README.md) · [互動重播](results/shades/model.html) · [Rust 實作](shades/cache.rs)

## 實驗三十三 · 迴圈開頭的運算能重用多少？

重用 Bootstrap `generate-utility` 開頭的六個敘述後，相較於實驗三十，整次編譯少了 **14,239 次表達式求值**和 **3.56% 的使用者態指令**。四種模式交錯量測時，使用者態 CPU 週期減少 2.9–3.4%。兩顆 CPU 的耗時結果一快一慢。

輸入固定、包含 1,024 個項目的合成迴圈快了 **2.73–2.84 倍**。Bulma 沒有符合條件的迴圈，後續框架量測仍以實驗三十為基準。

[量測與限制](results/licm/README.md) · [重用條件](licm/plan.rs) · [重用與失效次數](results/licm/licm-counts.json)

## 實驗三十二 · 哪些 Sass 函式與 mixin 最耗時？

Bootstrap 的 `generate-utility` 與 Bulma 的 `generate-color-palette` 本體各占完整編譯約 **20% 與 29% 的使用者態 CPU 週期**。Bootstrap 的 `divide` 雖占約四分之一的運算式求值次數，直譯本體只占 5–6% 週期。

本輪直接比較實驗三十與原版 sasso，Bootstrap 快 **2.32–2.39 倍**，Bulma 快 **4.24–4.33 倍**。依週期占比推算，即使求值階段加速 10 倍，Bootstrap 整體也只會達到原版的約 8.3–8.4 倍。

[量測與限制](results/profile32/README.md) · [互動模型](results/profile32/model.html) · [各函式與 mixin 的求值統計](results/profile32/profile32-owners.json)

## 實驗三十一 · 函式讀取全域變數後，還能重用結果嗎？

在重複掃描字串的合成測試裡，逐次比對全域值並在頻繁失效時暫停建立快取，讓固定值案例比實驗三十快 **19.66–21.80 倍**。每 64 次改值仍快 **9.01–9.64 倍**。若每次都改值，暫停機制讓額外指令成本從 27.17% 降至 1.93%。

Bootstrap 和 Bulma **沒有新增快取命中**，框架效能比較繼續採用實驗三十作為基準。

[量測與限制](results/dependencies/README.md) · [快取策略](dependencies/policy.rs) · [失效與重試統計](results/dependencies/dependencies-counts.json)

## 實驗三十 · 函式只有部分執行路徑能安全快取，還值得做嗎？

Bulma 的 **1,674 次字串轉換只需執行 21 次**。逐次檢查實際執行的敘述，每個函式閉包最多保留 32 筆結果，完整編譯比實驗二十九減少 **11.52%** 使用者態指令，兩輪加速 1.07–1.21 倍。Bootstrap 的 114 次候選呼叫都未通過安全檢查。

與原版 sasso 0.23.3 直接比較，累積加速在 Bulma 達到 **4.07–4.45 倍**，Bootstrap 達到 **1.93–1.99 倍**。輪流使用 21 種輸入的合成迴圈比實驗二十九快逾 10 倍。每次都讀取可變全域變數的案例則因反覆檢查多用 10% 指令。

[量測與限制](results/pathmemo/README.md) · [快取與安全檢查](pathmemo/cache.rs) · [命中統計](results/pathmemo/pathmemo-counts.json)

## 實驗二十九 · 重複執行的函式與 mixin 可以預編譯嗎？

兩種執行計畫接手 Bulma 的 **1,159 次字串模板函式呼叫與 446 次 map 迴圈**，完整編譯的使用者態指令數減少 **3.01%**。兩輪耗時比分別為 1.085× 和 0.995×。Bootstrap 沒有命中，兩輪耗時都增加約 3%。

Bulma 剩下最常進入直譯器的函式呼叫了 **1,674 次，輸入只有 21 種字串**。下一步值得驗證這些轉換能否安全重用。

[量測與限制](results/plans/README.md) · [執行計畫](plans/plan.rs) · [呼叫次數與參數分布](results/plans/plans-counts.json)

## 實驗二十八 · 哪些選擇器清單能省去解析？

先查快取，再檢查多選擇器清單中的每個項目，讓 Bootstrap 少解析 **152 組**、Bulma 少解析 **130 組**，和實驗二十七的預測一致。完整編譯分別少執行 0.62% 和 0.44% 的使用者態指令，耗時改善尚不穩定。

含 32 個無關選擇器的清單專測快了 **2.27–2.60 倍**。重複清單的最後一項是延伸目標時，先掃描清單多執行了 6.96% 的指令，先查快取只多 0.10%。

[量測與限制](results/lists/README.md) · [清單檢查](lists/guard.rs) · [解析與配置統計](results/lists/lists-counts.json)

## 實驗二十七 · 求值器優化後，時間花在哪裡？

重新量測實驗二十和二十六。Bootstrap 和 Bulma 的使用者態指令數分別減少 **6.30%** 和 **7.75%**，但完整編譯耗時沒有穩定改善。運算式仍占 Bootstrap 約 30%、Bulma 約 23% 的使用者態 CPU 週期。樣式規則和 `@extend` 合計約占兩成。

假設整個求值器加速 10 倍，模型估計相對原始 sasso，Bootstrap 完整編譯的 CPU 週期比為 **7.42–7.48 倍**，Bulma 為 **12.58–12.71 倍**。可下載互動模型，在本機開啟後調整各階段的成本。

[量測與限制](results/hotspots/README.md) · [互動模型](results/hotspots/model.html) · [選擇器統計](results/hotspots/hotspots-selectors.json)

## 實驗二十六 · 同單位的數字能直接運算嗎？

Bootstrap 有 15,733 次運算可以直接讀取同單位的兩個數字。相較實驗二十五，單次讀取版本少執行 **3.72%** 的使用者態指令，完整編譯耗時接近持平。反覆比較兩個 `rem` 值快了 **1.49–1.60 倍**，但比較 `1in` 和 `96px` 卻多執行了 16.60% 的指令。

用相同編譯旗標和原始 sasso 0.23.3 直接比較，歷次實驗累積的完整編譯加速比為 Bootstrap **2.03–2.08 倍**、Bulma **2.87–3.78 倍**。只有外層變數寫入專測在其中一輪超過 10 倍。

[量測與限制](results/dimensions/README.md) · [同單位運算](dimensions/numbers.rs) · [累積效能比較](tools/dimensions_total.py)

## 實驗二十五 · 解析時就能選好執行路徑嗎？

在解析時標記運算式，讓求值器跳過不可能命中的捷徑。相較實驗二十四，直接選擇執行路徑讓 Bootstrap 和 Bulma 的完整編譯分別少執行 **0.69%** 和 **0.11%** 的使用者態指令。兩輪耗時波動大，尚無法證實框架編譯能穩定加速。

重播包含匯入模組的解析流程時，Bootstrap 和 Bulma 的指令數分別增加 0.10% 和 0.06%。在 17 份量測輸入上，語法樹節點大小、配置次數及請求的位元組數都維持不變。

[量測與限制](results/dispatch/README.md) · [解析時分類](dispatch/plan.rs) · [執行路徑](dispatch/execute.rs)

## 實驗二十四 · 合併運算式能省下多少求值成本？

把函式呼叫和外層運算合併後，Bulma 的求值次數從 407,229 降到 341,989，減少 **16.02%**。相較實驗二十三，完整編譯少執行 **2.89%** 的使用者態指令，兩輪加速比都是 **1.04 倍**。Bootstrap 的求值次數少了 10.48%，耗時改善則不穩定。

使用計時版編譯旗標時，13,841 份 SCSS 的兩種輸出格式都和實驗二十三一致。一般最佳化測試版有四份深層巢狀輸入的堆疊溢位報錯位置改變，關閉融合時也會發生。

[量測與限制](results/fusion/README.md) · [融合條件](fusion/operators.rs) · [求值次數](results/fusion/fusion-visits.json)

## 實驗二十三 · 模組函式可以只解析一次嗎？

Bulma 的 83,033 次模組函式呼叫中，**81,379 次**沿用了先前解析的目標。相較實驗二十二，完整編譯少執行 **3.71%** 的使用者態指令。兩次耗時加速比為 1.07 倍和 0.98 倍，尚無法確認能穩定縮短時間。Bootstrap 和 Font Awesome 的測試入口都沒有走到這條路徑。

反覆呼叫經由 `@forward` 轉匯的內建函式時，完整編譯快了 **1.79–1.86 倍**。六種模式在 13,841 份 SCSS 的兩種格式都和實驗二十二一致。

[量測與限制](results/early/README.md) · [模組函式解析](early/resolve.rs) · [命名空間測試](early/checks.rs)

## 實驗二十二 · 哪些運算式值得快取？

在部分 map 查詢和色彩轉換重用上次結果，相較實驗二十，Bootstrap 和 Bulma 完整編譯分別少執行 **0.83% 和 1.34%** 的使用者態指令。在同一個執行檔中開關快取，兩個框架的耗時加速比分別為 1.00 倍和 1.06–1.07 倍。

把快取從一個鍵擴大到八個，Bulma 符合條件的 `map.get` 查詢命中率從 **21.4% 升到 96.2%**，整體只多省 0.06 個百分點的指令。輪替九個鍵的壓力測試則每次都落空，指令數增加 7.40%。

[量測與正確性檢查](results/reuse/README.md) · [運算式觀測工具](reuse/profile.rs) · [呼叫位置快取](reuse/last.rs)

## 實驗二十一 · 只改求值器，完整編譯能快十倍嗎？

以原版 sasso 為基準，實驗二十的完整編譯實測耗時換算成加速比，Bootstrap 為 **1.89–1.93 倍**，Bulma 為 **3.04–3.31 倍**。Font Awesome 兩次結果一快一慢。若以 CPU 週期衡量，只有反覆寫入外層變數的合成案例接近十倍。

運算式求值仍占 Bootstrap 約 32%、Bulma 約 27% 的使用者態 CPU 週期。假設求值器和選擇器處理都能快十倍，模型推估完整編譯相對原版可達 **7.83–8.17 倍**和 **11.87–13.09 倍**。

[量測與限制](results/audit/README.md) · [離線互動模型](results/audit/model.html) · [堆疊取樣工具](tools/audit_stacks.py)

## 實驗二十 · 找到一個變數要查幾層作用域？

在宣告參數和區域變數時記下位置，讓讀取和賦值共用，Bootstrap 和 Bulma 比實驗十九分別少執行 **7.38% 和 5.17%** 的指令。兩個框架的程序內完整編譯快了 **1.03–1.04 倍**。

在迴圈裡反覆讀寫外層變數，額外巢狀八層時快了 **2.43–2.64 倍**，128 層時快了 **16.30–16.68 倍**。Bootstrap 和 Bulma 實際量到的作用域鏈最長只有九層和七層。九種模式在 13,841 份 SCSS 上的 CSS 和編譯成敗均與實驗十九一致，四份深層巢狀輸入的堆疊溢位診斷位置有差異。

[量測與正確性檢查](results/bindings/README.md) · [讀取位置快取](bindings/resolve.rs) · [共用變數位置表](bindings/directory.rs)

## 實驗十九 · 內建函式可以省下哪些步驟？

相較於實驗十八，直接處理數值型 `hsl()`、簡單的 `math.div()` 和鍵位置查詢等操作，讓 Bulma 少執行 **8.43%** 的指令，峰值記憶體從約 **52.9 MiB 降至 46.8 MiB**。每個程序編譯兩次，Bulma 按 CPU 時間計快了 **1.08–1.10 倍**，Bootstrap 幾乎不變。

在 1,024 項 map 中每次查不同鍵，省去 `list.index(map.keys($table), $key)` 的暫存清單並按需建立位置索引，讓程序內完整編譯快了 **27.91–27.98 倍**。直接用 `map.get()` 查值的另一個測試快了 **7.30–7.39 倍**。兩個框架都沒用到新索引。

[量測與正確性檢查](results/intrinsic/README.md) · [內建函式](intrinsic/ops.rs) · [位置索引](intrinsic/positions.rs)

## 實驗十八 · 迴圈裡哪些運算值得重用？

同一個迴圈查詢 1,024 項 map 的最後一個鍵 2,048 次，重用查詢結果讓程序內完整編譯快了 **12.03–13.68 倍**。每次改查不同鍵，加速就消失了。Bootstrap 和 Bulma 都沒有命中這項快取。

相對於實驗十七的 `freeze` 版本，快取整個運算式讓 Bootstrap 和 Bulma 分別多執行 3.17% 和 3.91% 的指令。改成預先處理內建函式的固定參數，每次讀取最新的變數值，指令數分別減少 **6.51% 和 3.36%**。第二輪兩個框架的程序內編譯時間都幾乎沒變。13,841 份 SCSS 的 CSS 和編譯成敗一致，四份深層巢狀輸入的堆疊溢位診斷位置有差異。

[量測與正確性檢查](results/partial/README.md) · [運算式重用](partial/plan.rs) · [固定參數處理](partial/recipe.rs)

## 實驗十七 · 複製 Sass 值要花多少成本？

編譯 Bulma 時，429,320 次 `Value::clone` 合計只要求配置 **7,732 bytes**。讓同一個 AST 節點重用常數清單和 map，Bulma 完整編譯少執行 **2.08%** 的指令，合成迴圈快 **5.42–5.72 倍**。只要最後一個元素改用迴圈變數，加速效果就消失。

把 `Value` 從 40 bytes 縮到 32 bytes，搭配運算元連續配置、常數集合共享和單位重用，Bulma 的記憶體峰值從約 **54.3 MiB 降到 50.1 MiB**。框架編譯時間沒有穩定改善。固定版 sass-spec 的 13,841 份 SCSS 輸入中，CSS 與編譯成敗都相同，四份深層巢狀案例的堆疊溢位診斷有差異。

[測量與診斷差異](results/storage/README.md) · [常數集合共享](storage/freeze.rs) · [單位重用](storage/pool.rs)

## 實驗十六 · `@extend` 的登記順序如何影響效能？

在 1,024 組互不相依的合成案例中，先登記延伸、再出現目標規則時，依類別直接查找登記區段，讓同一程序內的完整編譯快了 **28.01–30.55 倍**。每次開新程序、與原版 sasso 相比，則快了 **15.10–16.12 倍**。若目標規則先出現，有效的做法是用反向索引按順序排定批次，並跳過沒有相依關係的工作。

Bootstrap 和 Bulma 都沒用到登記區段查找。批次索引、相依性檢查和重寫結果共享一起啟用時，與實驗十五的設定相比，完整編譯分別少執行 **4.89% 和 2.59%** 的指令。八種模式在 389 個 sass-spec 案例的兩種輸出格式下結果一致。

[測量與驗證](results/extend/README.md) · [批次排程與結果共享](extend/index.rs) · [登記區段查找](extend/direct.rs)

## 實驗十五 · 哪些選擇器可以略過 `@extend`？

先篩掉不含延伸目標的簡單選擇器，再對產生單一宣告的 mixin 做特化，Bootstrap 完整編譯少執行 **14.55%** 的使用者模式指令，Bulma 則少 **8.65%**。相較於實驗十四，Bootstrap 的程序記憶體峰值從 38.4 MiB 降至約 **28.2 MiB**。另外試做的宣告合併緩衝區，在多數案例上增加了指令數。

每次開新程序、與原版 sasso 比較時，累積優化讓 Bootstrap 快 **1.45–1.52 倍**、Bulma 快 **2.26–2.40 倍**。Font Awesome 和大型生成案例沒有穩定加速。

[分階段測量與輸出差異](results/output/README.md) · [選擇器篩選](output/selector.rs) · [Mixin 與宣告寫入](output/path.rs)

## 實驗十四 · 把整個 SassScript 函式編成原生程式碼

沿用實驗十三的原生迴圈後，再把參數綁定、區域變數、分支和回傳值一起編譯，Bootstrap 的 1,766 次 `divide()` 呼叫有 **1,707 次**命中。連簡單引數也直接讀取時，兩輪完整編譯都少執行 **8.17%** 的使用者模式指令。已啟動的程序快 **1.11–1.18 倍**，每次開新程序則快 **1.04–1.09 倍**。

Bulma 的快取已經省掉大部分重複計算，這次只再省約 0.5% 的指令。對 1,024 個不同顏色進行加權計算，則能省約 46%。

[實驗結果與驗證](results/functions/README.md) · [函式分析](functions/specialize.rs) · [生成的 Rust](results/functions/functions.rs)

## 實驗十三 · 把 SassScript 迴圈編譯成原生程式碼

把無單位數值的 `@while` 迴圈預先編成 Rust 後，在已啟動的程序內，刻意加重迴圈負載的案例比暫存器 VM 快 **12.97–13.00 倍**。Bootstrap 完整編譯只快 **1.03–1.06 倍**。光是重用兩份迴圈指令就能少執行 2.81% 的使用者模式指令，再換成原生程式碼則多省 3.09%。Bulma 沒有命中任何迴圈。

每次開新程序編譯時，長迴圈案例的加速降至 **1.51–1.72 倍**，Bootstrap 則沒有穩定加速。三組原生程式碼都在建置時預先產生。若每次編譯 Sass 都重新產生並編譯 Rust，花的時間會超過省下的時間。

[效能、建置成本與限制](results/aot/README.md) · [程式碼產生器](tools/aot_generate.py) · [生成的 Rust](results/aot/kernels.rs)

## 實驗十二 · 把 Sass 的值縮到 40 bytes，能省下多少成本？

把 Rust 的 `Value` 從 64 縮到 40 bytes 後，Bulma 編譯時的記憶體峰值從實驗十一的 **72.1 MiB 降到 63.1 MiB**，使用者模式指令數減少 1.05%。直接計算簡單的無單位數值，又省下 2.53% 的指令。這個數值判斷也有成本，在完全沒命中的大型案例上慢了約 4.5%。

兩輪獨立程序測量中，累積優化後的 Bulma 完整編譯比原版 sasso 快 **2.29–2.61 倍**。另在數值測試中發現 27 個與 Dart Sass 不同的餘數結果。獨立修正版通過該測試的全部 2,560 個運算，未納入效能計時。

[完整量測與記憶體分析](results/values/README.md) · [各版本](values/targets.mk) · [數值運算](values/numeric.rs) · [餘數差異](results/values/value-matrix.json)

## 實驗十一 · 每次啟動新程序，完整編譯能快多少？

兩輪測試中，Bulma 1.0.4 的完整編譯時間從原版 sasso 的 **180.30–198.01 ms** 降到 **89.60–93.29 ms**。新版結合實驗七和這輪新增的字串模板優化。單獨比較新增的部分，使用者模式指令數減少 17.52%，新程序執行時間加速 1.19–1.23 倍。

各次編譯都從原始碼開始，沒有沿用上一次的編譯狀態。Bulma 有 11,854 組巢狀函式呼叫可以合併成一次字串組合。Bootstrap 和 Font Awesome 都沒有符合條件的呼叫。另一項強制內聯實驗反而增加了指令數。

[完整量測與限制](results/templates/README.md) · [字串模板實作](templates/plan.rs) · [獨立程序量測](tools/template_process.py)

## 實驗十 · 換一個模組變數，需要重算整個框架嗎？

在 10,000 條產生的應用規則中，修改 100 條規則讀取的 Bulma 顏色綁定，耗時從 **73.99–77.46 ms 降到 1.11–1.30 ms**，比實驗九已建立快取的編譯程序快 **59–67 倍**。Bootstrap 換色快 37–43 倍。修改影響全部規則的函式引數則快 6.3–6.8 倍。

這個 Rust 原型保存模組公開的純量值，也能用新引數重新執行符合條件的函式。框架檔案改動時仍會重建整個模組。首次編譯與單純修改本地變數都沒有穩定加速。

[量測與限制](results/modules/README.md) · [擷取模組成員](modules/exports.rs) · [更新綁定](modules/snapshot.rs) · [驗證](tools/module_bench.py)

## 實驗九 · 改一個變數，需要重算幾條規則？

在 Bulma 1.0.4 加上 10,000 條產生的應用規則中，這個 Rust 原型會追蹤變數與函式的相依關係。保留同一個編譯程序時，修改影響 100 條規則的間距變數，重編譯比完整編譯快 **51.05–72.21 倍**。改動全部規則共用的間距，則快 **5.05–5.93 倍**。

把同樣 100 條規則從藍色改成紅色，如果兩種顏色已經讀入，切換本地變數只需 **1.57–2.11 ms**。直接修改框架成員的綁定會重算整個 Bulma，需 **83.89–99.49 ms**。兩種寫法在展開和壓縮模式下分別產生相同的 CSS。首次建立快取多用約 12% 指令。這項實驗只處理受限的單行宣告和扁平規則。

[量測與限制](results/rules/README.md) · [相依分析](rules/plan.rs) · [增量編譯](rules/session.rs) · [驗證](tools/rule_bench.py)

## 實驗八 · 修改樣式後，多久能拿到新 CSS？

入口檔先以具名 `@use` 載入 Bulma，後面接 4,000 條獨立的應用規則。修改所有規則共用的間距變數後，兩輪重編譯耗時 **6.44–7.46 ms**，完整編譯為 **67.80–87.75 ms**，加速比 **10.54–11.76×**。放大到 10,000 條規則後，單輪測得 3.95×。

這個 Rust 原型只處理 CSS 輸出，第一次仍須完整編譯。每次修改都會重新解析匯入路徑並逐檔比對內容。依賴變動、應用程式引用模組成員或使用 `@extend` 時會回到完整編譯。另一個實驗把函式快取擴展到數值和字串等輸入，對重複運算有幫助，對三套框架沒有穩定改善。

[完整量測與限制](results/incremental/README.md) · [跨次編譯快取](incremental/edit.rs) · [函式快取](incremental/scalars.rs) · [依賴變動測試](tools/edit_files.py)

## 實驗七 · 哪些函式呼叫能直接重用結果？

Bulma 在一次編譯裡計算了 10,055 次亮度，只有 221 種顏色輸入。對符合條件的 Sass 函式加入有容量上限的快取後，**97.8% 的亮度計算可以重用**。單用快取，兩輪完整編譯的加速比分別是 1.74× 和 1.75×。

結合快取、六種內建函式特化和上一輪的迴圈 VM 後，Bulma 和 Bootstrap 的 CPU 指令數分別減少 **52.3%** 和 **34.6%**。Bulma 的峰值記憶體減少 30.1%，Bootstrap 則增加 6.3%。Font Awesome 沒有穩定的時間改善。這些原型都以 Rust 實作，僅套用在實驗用的 sasso 副本。

[完整量測、記憶體與對照組](results/builtins/README.md) · [快取條件與實作](builtins/memo.rs) · [內建函式特化](builtins/direct.rs)

## 實驗六 · 位元碼應該涵蓋多大的範圍？

把整段純數值 `@while` 迴圈編成暫存器指令後，Bootstrap 5.3.8 兩輪完整編譯的加速比為 **1.39–1.42×**，第一輪從 44.87 ms 降到 32.25 ms。Bulma 沒有符合條件的迴圈，Font Awesome 雖然命中 113 次，總共只執行 2,900 條虛擬機指令。

這輪固定使用 Rust。Bootstrap 與 Bulma 的變數讀取有九成以上命中局部槽位。搭配逐式位元碼後，雖然能處理 Bootstrap 約 67% 的運算節點，完整編譯卻比原版多花 4% 時間。整段迴圈版本能把中間數值留在暫存器，省去每次反覆查找變數與建立 Sass 值的成本。

[完整量測、限制與重現方式](results/vm/README.md) · [變數槽位](vm/slots.rs) · [運算式位元碼](vm/tape.rs) · [迴圈虛擬機](vm/registers.rs)

## 實驗五 · 哪些工作能快十倍？

這次固定使用 Rust 和 sasso 的 `ScopedAlloc`，分別測量三種減少重複工作的方式。數字是兩次測量的完整編譯加速比。

| 路徑 | 測試條件 | 加速比 |
|---|---|---:|
| 字串鍵延遲索引 | 8,192 筆 Map，逐鍵讀取 | 33.6–36.9× |
| 整數迴圈特化 | 64 次函式呼叫，每次迴圈 31 次 | 11.9–15.3× |
| 獨立元件共用 CSS 片段 | 400 個元件共用 16 種顏色，每次重新建立快取 | 21.5–25.5× |

前兩項編譯器原型在 Bootstrap、Bulma 和 Font Awesome 都沒有同等幅度的改善。獨立計數顯示，60,426 次 Map 查找與 70,788 次函式檢查皆未命中這兩條快速路徑。第三項需要呼叫者保證元件彼此獨立，名稱只能用於直接插值。顏色增加到 400 種時，這項優勢消失。這些測試使用獨立的 sasso 原始碼副本，未改動正式編譯器。

[完整量測、限制與重現方式](results/runtime/README.md) · [Map 實作](runtime/map-index.patch) · [迴圈特化](runtime/reduction.rs) · [元件產生器](runtime/components.rs)

## 實驗四 · SassScript 求值與完整編譯

重用同一棵 AST 時，Rattle 在變數作用域案例的求值耗時少約 **18%**，大量 `@extend` 少約 **32%**。完整編譯與啟用 sasso CLI 配置器的 Rust 相比，這兩項分別少 **19–20%** 和 **7–8%**，使用者自訂函式則多 **13–22%**。大型 Map 字面值的完整編譯耗時少 **17–19%**，單看求值卻多 **10–12%**。大型樣式表與巢狀 Map 查找在兩輪的快慢方向不同，另做 12 輪交錯測試後差距都在 0.5% 以內。目前建議保留 Rust 主線，優先分析作用域與選擇器擴展。

11 個測試檔分別以展開和壓縮格式輸出，CSS 都與 Dart Sass 1.104.1 逐位元組一致。這次的實驗版本支援自包含的測試檔案，將函式與模組參照換成具體型別，停用外部自訂函式。求值語義由差異測試檢查。詳見[量測方法與移植調整](results/eval/README.md)。

## 實驗三 · SCSS 解析器

兩次量測中，採用各自預設的記憶體配置器時，Rattle 在 9 個檔案中有 8 個解析較快。對照 sasso CLI 使用的 `ScopedAlloc`，Rattle 在 3 個檔案上較快。大型 map 的解析耗時減少 **25–26%**，每多保留一棵 AST 的常駐記憶體增加約 **25%**。選擇器列表的解析耗時增加 **32–35%**。這些數字只涵蓋建立與釋放 AST 的過程。

四個版本在 272 份 SCSS 輸入上產生相同的 AST 文字表示，另有 272 個刻意截斷的案例，錯誤內容和位置也一致。[游標函式](cursor/src/lib.rt)的 [AnTT 規格](cursor/specs/Lib.antt)涵蓋換行後回到第 1 欄、其餘字元前進一欄、行列值達到 `u32::MAX` 時停止遞增。若將換行後的欄位改為 0，證明就會失敗。完整語法與 Dart Sass 相容性仍需另行驗證。

詳見[實驗設計、數據與建置成本](results/parser/README.md)。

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
make bench-parser BENCH_ARGS="--cpu 4 --rounds 6"
make profile-parser
make bench-eval BENCH_ARGS="--cpu 14 --rounds 4"
```

| 指令 | 內容 |
|---|---|
| `make test` | 執行四組實驗，涵蓋 474,241 筆重播、1,632 筆解析與 132 筆 CSS 比對，並核對 Dart Sass 輸出摘要。預設目標。 |
| `make proof` | 單獨檢查選擇器、進位判斷和游標的合約、證明與型別，不需要先產生語料。 |
| `make mutation` | 先確認證明成立，再分別讓暫存副本漏記百分號、錯過半數進位、換行後回到第 0 欄，確認三項證明皆失敗。 |
| `make layout` | 列出 Rust 和 Rattle 的 AST 型別大小，單位為 bytes。 |
| `make bench` | 實驗一先跑逐筆比對，再交錯計時，寫出 `build/results.json`。預設選第一個可用 CPU、四輪 ABBA。 |
| `make bench-numbers` | 執行實驗二，將數字輸出耗時寫入 `build/numbers.json`。 |
| `make bench-parser` | 執行實驗三，將解析耗時與記憶體用量寫入 `build/parser.json`。 |
| `make bench-eval` | 量測求值與完整編譯，將耗時寫入 `build/eval.json`。 |
| `make parity-eval` | [安裝固定版本](results/eval/README.md#reproduce)後，直接與 Dart Sass 1.104.1 比對。 |
| `make test-runtime test-runtime-units` | 另外驗證實驗五的三個原型與上游單元測試，需要 GNU patch。 |
| `make bench-runtime` | 量測實驗五的重複工作與對照組，寫入 `build/runtime.json`。 |
| `make bench-frameworks` | [安裝三套框架](results/runtime/README.md#reproduce)後，量測包含實際檔案載入的完整編譯。 |
| `make test-vm test-vm-units` | [安裝測試依賴](results/vm/README.md#reproduce)後，比對四個版本、原版與 Dart Sass，並執行上游單元測試。 |
| `make bench-vm` | 比較變數槽位和兩種位元碼策略。設定 `VM_CONFIRM=1` 會在三套框架與數值案例上加測組合版。 |
| `make test-builtins test-builtins-units` | [安裝測試依賴](results/builtins/README.md#reproduce)後，比對 CSS 與診斷輸出，並執行上游單元測試。 |
| `make bench-builtins` | 比較內建函式特化、單次編譯內的快取與整合版。設定 `CALL_CONFIRM=1` 會反轉版本順序並縮小測試集。 |
| `make test-edits test-edits-units` | [安裝測試依賴](results/incremental/README.md#reproduce)後，驗證修改、還原、依賴失效與上游單元測試。 |
| `make bench-edits` | 比較建立快取、重編譯與擴展函式快取的耗時。不同樣式規模的量測指令見實驗報告。 |
| `make test-rules test-rules-units` | [安裝測試依賴](results/rules/README.md#reproduce)後，核對輸出、受影響的規則數與上游單元測試。 |
| `make bench-rules` | 量測修改不同範圍、重建框架和第一次建立快取的成本。 |
| `make test-modules test-modules-units` | [安裝測試依賴](results/modules/README.md#reproduce)後，驗證模組成員、快取失效與上游單元測試。 |
| `make bench-modules` | 比較修改模組綁定、函式引數與建立快取的耗時。 |
| `make test-templates test-templates-units` | [安裝測試依賴](results/templates/README.md#validation-and-reproduction)後，核對模板輸出、命中次數和單元測試。 |
| `make bench-templates` | 量測記憶體內的完整編譯。另有[獨立程序量測](tools/template_process.py)。 |
| `make test-values test-values-units test-value-matrix` | [安裝測試依賴](results/values/README.md#reproduce)後，核對值布局、單元測試及餘數修正。 |
| `make bench-values` | 比較三種值布局和無單位數值捷徑的完整編譯成本。 |
| `make test-aot test-aot-units` | [安裝測試依賴](results/aot/README.md#reproduce)後，比對四種模式的輸出及執行上限。 |
| `make bench-aot` | 比較直譯、VM、重用指令與原生迴圈，另測每次開新程序的時間。 |
| `make test-functions test-functions-units` | [安裝測試依賴](results/functions/README.md#reproduce)後，驗證整個函式的原生執行與一般求值。 |
| `make bench-functions` | 比較預編譯函式、簡單引數捷徑與既有原生迴圈。 |
| `make test-output test-output-units` | [安裝測試依賴](results/output/README.md#reproduce)後，比對六種輸出模式並執行單元測試。 |
| `make profile-output`、`make bench-output` | 量測各階段成本，再個別比較選擇器篩選、mixin 特化及宣告合併。 |
| `make test-extend test-extend-units test-extend-spec` | [安裝測試依賴](results/extend/README.md#reproduce)後，驗證兩個實驗程式、單元測試和固定版本的 SCSS 子集。 |
| `make profile-extend`、`make bench-extend`、`make bench-extend-direct` | 量測延伸各階段成本，比較兩種登記順序。 |
| `make test-storage test-storage-spec` | [安裝測試依賴](results/storage/README.md#reproduce)後，驗證八個執行檔，並比對固定版 sass-spec 的 UTF-8 SCSS 輸入。 |
| `make profile-storage`、`make bench-storage`、`make bench-storage-follow` | 統計配置次數與容量，量測 AST 和 Sass 值的儲存方式。 |
| `make test-recipe`、`make test-partial-spec`、`make bench-partial`、`make bench-recipe` | 驗證兩種部分求值策略，量測運算式重用和內建函式的固定參數處理。 |
| `make test-positions`、`make test-intrinsic-spec`、`make bench-intrinsic`、`make bench-positions`、`make cpu-intrinsic` | 檢查內建函式和鍵位置索引，量測編譯時間與程序 CPU 時間。 |
| `make test-directory`、`make test-bindings-spec`、`make bench-bindings`、`make bench-directory`、`make bench-binding-depth` | 比較變數位置快取、共用位置表及巢狀深度對效能的影響。 |
| `make test-audit`、`python3 tools/audit_model.py --source results/audit --check` | 驗證量測版本，並以已發表的數據重算加速模型。 |
| `make test-reuse`、`make test-reuse-spec`、`make bench-reuse` | 驗證運算式快取，並比較保留一個鍵和八個鍵的成本。 |
| `make test-early`、`make test-early-spec`、`make bench-early` | 驗證命名空間和函式定義切換，量測重複呼叫模組函式的成本。 |
| `make test-fusion-visits`、`make test-fusion-spec`、`make test-fusion-timed-spec`、`make bench-fusion` | 比對六種運算式融合的求值次數、診斷和完整編譯耗時。 |
| `make test-dispatch`、`make test-dispatch-spec`、`make test-dispatch-timed-spec`、`make bench-dispatch` | 比對解析時分類的記憶體成本、求值路徑、解析與完整編譯時間。 |
| `make test-dimensions`、`make test-dimensions-spec`、`make test-dimensions-timed-spec`、`make bench-dimensions`、`make bench-dimensions-total` | 驗證單位運算，和前一版及原始 sasso 比較效能。 |
| `make test-hotspots`、`make test-hotspots-selectors`、`make bench-hotspots` | 重測六組完整編譯，分階段統計 CPU 週期、指令與配置請求。 |
| `make test-lists`、`make test-lists-spec`、`make test-lists-timed-spec`、`make bench-lists` | 比較快取順序對選擇器解析、來源對應和完整編譯的影響。 |
| `make test-plans`、`make test-plans-units`、`make test-plans-spec`、`make test-plans-timed-spec`、`make bench-plans` | 驗證函式與 mixin 執行計畫，分別量測成本 |
| `make test-pathmemo`、`make test-pathmemo-units`、`make test-pathmemo-spec`、`make test-pathmemo-timed-spec`、`make bench-pathmemo`、`make bench-pathmemo-stock` | 驗證結果快取，與實驗二十九及原版 sasso 比較 |
| `make test-dependencies`、`make test-dependencies-units`、`make test-dependencies-spec`、`make test-dependencies-timed-spec`、`make bench-dependencies` | 比較全域變數相依性檢查與自適應快取 |
| `make test-profile32`、`make test-profile32-owners`、`make bench-profile32`、`make bench-profile32-focus` | 比較實驗二十六、實驗三十和原版 sasso，量測指定 Sass 函式與 mixin 的成本 |
| `make test-licm`、`make test-licm-units`、`make test-licm-spec`、`make test-licm-timed-spec`、`make bench-licm`、`make bench-licm-cycles` | 驗證迴圈開頭的運算重用，量測完整編譯的耗時、指令與 CPU 週期 |
| `make test-shades`、`make test-shades-units`、`make test-shades-spec`、`make test-shades-timed-spec`、`make test-shades-trace`、`make bench-shades`、`make bench-shades-cycles`、`make bench-shades-memory` | 驗證顏色重用、記錄 HSL 呼叫順序並量測完整編譯 |
| `make test-contrast`、`make test-contrast-units`、`make test-contrast-spec`、`make test-contrast-timed-spec`、`make test-contrast-matrix`、`make test-contrast-stop`、`make bench-contrast`、`make bench-contrast-cycles`、`make bench-contrast-memory`、`make bench-contrast-stop` | 驗證跨敘述融合，量測不同失敗處理策略 |
| `make test-scan`、`make test-scan-units`、`make test-scan-spec`、`make test-scan-timed-spec`、`make test-scan-matrix`、`make bench-scan`、`make bench-scan-cycles`、`make bench-scan-memory`、`make bench-scan-styles` | 驗證配色迴圈的執行結果，量測延後寫入與重用前景色的效益 |
| `make test-tailguard`、`make test-tailguard-units`、`make test-tailguard-spec`、`make test-tailguard-timed-spec`、`make bench-tailguard`、`make bench-tailguard-cycles`、`make bench-tailguard-control` | 驗證迴圈提早結束的條件，與手動移除迴圈的效果比較 |
| `make test-profile38`、`make bench-profile38`、`make bench-profile38-focus`、`make bench-profile38-extend` | 比較實驗三十與三十七，分析 Sass 呼叫和延伸規則的成本 |
| `make test-segments`、`make test-segments-units`、`make test-segments-spec`、`make test-segments-timed-spec`、`make test-segments-maps`、`make bench-segments`、`make bench-segments-pairs`、`make bench-segments-stock`、`make bench-segments-memory` | 比較四種選擇器共用方式，驗證輸出與來源映射，量測耗時和記憶體 |
| `make test-finish`、`make test-finish-units`、`make test-finish-spec`、`make test-finish-timed-spec`、`make test-finish-maps`、`make bench-finish` | 量測選擇器篩選和直接建立清單的成本，驗證輸出與來源映射 |
| `make test-arguments`、`make test-arguments-units`、`make test-arguments-spec`、`make test-arguments-timed-spec`、`make test-arguments-maps`、`make bench-arguments`、`make bench-arguments-scratch` | 比較位置引數、表達式求值與緩衝區回收，檢查 CSS、診斷和來源映射 |
| `make test-splice`、`make test-splice-units`、`make test-splice-spec`、`make test-splice-timed-spec`、`make test-splice-maps`、`make bench-splice`、`make bench-splice-stock`、`make bench-splice-memory` | 比較插值、緩衝區回收與巢狀範本，量測完整編譯耗時及記憶體 |
| `make test-utility`、`make test-utility-units`、`make test-utility-spec`、`make test-utility-timed-spec`、`make test-utility-maps`、`make bench-utility`、`make bench-utility-stock`、`make bench-utility-memory`、`make bench-utility-control` | 比較迴圈重用、資料變更後的退回流程與重複執行基準版本的結果 |
| `make test-leaf`、`make test-leaf-units`、`make test-leaf-spec`、`make test-leaf-timed-spec`、`make test-leaf-maps`、`make bench-leaf`、`make bench-leaf-stock`、`make bench-leaf-memory` | 比較單一 class 選擇器、直接傳遞規則與字串串接的成本 |
| `make test-prune`、`make test-prune-units`、`make test-prune-spec`、`make test-prune-timed-spec`、`make test-prune-maps`、`make bench-prune`、`make bench-prune-stock`、`make bench-prune-memory` | 量測提前排除無關目標、直接替換與逐組產生選擇器的成本 |
| `make test-profile46`、`make test-profile46-trim`、`make bench-profile46`、`make bench-profile46-focus`、`make bench-profile46-extend` | 比較實驗三十七與四十五的編譯階段、Sass 呼叫、配置和選擇器裁剪成本 |
| `make test-coverage`、`make test-coverage-units`、`make test-coverage-spec`、`make test-coverage-timed-spec`、`make test-coverage-maps`、`make bench-coverage` | 比較借用選擇器組件及偽類名稱前後的完整編譯成本 |
| `make test-reads`、`make test-reads-units`、`make test-reads-spec`、`make test-reads-timed-spec`、`make test-reads-maps`、`make test-reads-sharing`、`make test-reads-phases`、`make bench-reads` | 量測變數讀取、值複製、斜線除法與插值的成本 |
| `make test-callcost`、`make test-callcost-units`、`make test-callcost-spec`、`make test-callcost-timed-spec`、`make test-callcost-maps`、`make test-callcost-owners`、`make test-callcost-detach`、`make bench-callcost` | 追蹤內建函式的複製次數，測試移交參數和重用區域 map 的效果 |
| `make test-writeidx`、`make test-writeidx-units`、`make test-writeidx-spec`、`make test-writeidx-timed-spec`、`make test-writeidx-maps`、`make test-writeidx-sequences`、`make bench-writeidx` | 測試弱引用失效、字串鍵索引和不同規模的 map 寫入 |
| `make test-passargs`、`make test-passargs-units`、`make test-passargs-spec`、`make test-passargs-timed-spec`、`make test-passargs-maps`、`make bench-passargs` | 追蹤函式和 mixin 的複製與作用域建立次數，測試借用參數和直接讀取模組字串 |
| `make test-chains`、`make test-chains-units`、`make test-chains-spec`、`make test-chains-timed-spec`、`make test-chains-maps`、`make test-chains-stress`、`make profile-chains`、`make bench-chains` | 合併 map 重用和參數借用，驗證巢狀呼叫並量測作用域切換成本 |
| `make test-truth`、`make test-truth-units`、`make test-truth-spec`、`make test-truth-timed-spec`、`make test-truth-maps`、`make test-truth-matrix`、`make test-truth-plans`、`make bench-truth` | 驗證短路、括號和回傳值，量測條件判斷及選擇性複製對完整編譯的影響 |
| `make test-branch`、`make test-branch-units`、`make test-branch-spec`、`make test-branch-timed-spec`、`make test-branch-maps`、`make test-branch-matrix`、`make test-branch-inspect`、`make test-branch-fallback`、`make bench-branch` | 測試比較直接回傳布林值、短路跳轉和空字串辨識，追蹤其餘比較的運算元 |
| `make test-units`、`make test-units-rust`、`make test-units-spec`、`make test-units-timed-spec`、`make test-units-maps`、`make test-units-matrix`、`make test-units-colors`、`make bench-units` | 測試帶單位的數值迴圈與兩層快取，統計重複的顏色參數 |
| `make test-chroma`、`make test-chroma-rust`、`make test-chroma-spec`、`make test-chroma-timed-spec`、`make test-chroma-maps`、`make test-chroma-matrix`、`make test-chroma-traffic`、`make bench-chroma` | 測試單色與雙色函式快取、相依性變動和配置成本 |
| `make test-adaptive`、`make test-adaptive-rust`、`make test-adaptive-spec`、`make test-adaptive-timed-spec`、`make test-adaptive-maps`、`make test-adaptive-matrix`、`make test-adaptive-traffic`、`make bench-adaptive` | 測量延後擴表、色盤輪替、字串與顏色回傳值的重用效果 |
| `make profile-parser` | 量測三次 Rattle 建置耗時，寫入 `build/parser-profile.json`。 |
| `make clean` | 移除本專案的 build 目錄及產生的原始碼，保留 Bazel 快取。 |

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
