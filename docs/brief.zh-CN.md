# 多备齐 7 单，得给几家客户打电话？

CrunchCo 有 146 份订单，最迟要在平安夜当天发货。按发货日期依次配货，现货能备齐 82 单。用同一批库存重新排单，能备齐 89 单。那谁得等？

Holiday Rush for CrunchCo 用 InterSystems Supply Chain Orchestrator 的数据对比两套拣货方案。OpenEvolve 让 14 份原本要等的订单有了货，同时推迟了 7 份原本能发的订单。这样净增 7 单，共能备齐 89 单、182 个礼篮。被推迟的 7 单涉及 6 家客户，光是 Hearthside Gifts 就有两单。

切换到 **Fewest deferrals**（最少延期），照样能备齐 89 单。只需联系 4 家客户，为 5 单改期。代价是少发两个礼篮，从 182 个减到 180 个。

如果原来的 82 单都不能动呢？只要打包前再收到 7 包拐杖糖，且剩余保质期符合要求，就能保留这 82 单，再多备齐 7 单。验收入库前，这 7 包糖只参与预测，不会出现在拣货单上。

[试用调度工具](https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/a9b18c1cf7355ccda316aea80e5f694b14ec1ed8/demo/index.html)，先选 **Dec 14** 和 **No hold**。打开 **Who needs a call?**，切到 **Fewest deferrals**。在 **What if a delivery arrives?** 中把补货量调到 7 包。

[Holiday Rush for CrunchCo](https://openexchange.intersystems.com/package/Holiday-Rush-for-CrunchCo) · [源码与计算依据](https://github.com/renaesop/crunchco-holiday-rush/blob/e9eaa92321ccd3bb03826b7908ac934de076b7e3/README.md#can-we-cover-more-christmas-orders)

*结果仅基于 12 月 11 日比赛数据快照，保留 12 月 14 日及之前的全部既有安排，不额外冻结批次。OpenAI Codex 参与开发、测试、初稿撰写及校对，Gemini Neon 协助润色。*
