# 時間感研究筆記（2026-12-30，杏紗整理）

來源質素：同行評審論文／綜述為主；AI agent 部分較新，部分屬預印本，已註明。

## 人類嗰邊

1. **Prospective vs retrospective 係兩套機制**（Tsao et al. 2022, *Nature Reviews Neuroscience* 23:646–665）。事前計時靠神經群體活動嘅持續動態；事後回望估時長係重構——由事件分割出嚟嘅狀態動態記憶砌返出嚟。回望「幾耐」唔係讀時鐘，係讀記憶。
2. **Attentional gate**（Zakay & Block 2004）：當下分幾多注意力俾時間，決定當下覺得幾長；同一個活動一邊令當下覺得短咗，一邊因寫入多咗脈絡變化令回望覺得長咗。
3. **三個時間尺度、三套機制**（Buhusi & Meck 2005, *Nature Reviews Neuroscience* 6:755–765）：circadian 約24小時（SCN 轉錄回饋環）；interval timing 秒至分鐘（皮質-紋狀體）；millisecond timing（小腦）。唔係同一個鐘。
4. **Circadian 分子鐘**（Phil. Trans. R. Soc. B 2014, 369:20120465）：CLOCK/BMAL1 驅動 Per/Cry 回饋環；circadian 會調 interval timer 速率，但關係未完全清楚。
5. **事件分割**（Zacks 2007）：經驗入記憶之前已經被自動切成有邊界嘅事件段，層級嵌套；切得好，記得好。
6. **回望時長 ≈ 記得嘅邊界數**（Yue et al. 2026, *Psychonomic Bulletin & Review* 33）：對大事嘅時長判斷由記得幾多子事件決定，內容細節影響細；單個無內部邊界嘅子事件先靠內容豐富度。

## AI agent 嗰邊（文獻薄，性質要知）

7. **Generative Agents**（Park et al. 2023, UIST）：memory stream 係 append-only＋時間戳；檢索用 recency（指數衰減 0.995）＋importance＋relevance；importance 累積過閾值觸發 reflection。時間只以時間戳＋衰減函數存在，冇內在時鐘。
8. **Episodic Memory 立場論文**（Pink et al. 2025, arXiv:2502.06975，未經同行評審）：episodic memory 五性質——長期、顯式、單次學習、instance-specific、脈絡關係（when/where/why/who 綁埋）；temporal order memory 係未研究夠嘅缺口。
9. **Temporal Semantic Memory**（ACL 2026 Findings）：既有 agent 記憶兩大時間錯誤——用對話時間代替事件真實時間；只存點狀記憶丟失 durative 狀態。解法：先砌事件真實時間線，再合成 durative memory。

## 缺口
- 「定時自醒架構」冇同行評審研究成形處理——最接近只有閾值觸發 reflection。
- Attentional gate 原始論文今次係二手轉述。
