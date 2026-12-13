# Alpha158–GRU｜从截面预测到订单回测

[量化研究作品集](https://github.com/crisen-7/option-risk-metrics-cn/blob/main/PORTFOLIO.md)　/　02 组合构建　·　[原报告 PDF](reports/alpha158-gru-order-backtest-2026-10-28.pdf)　·　[净值与参数](research-notes.md)　·　[基准复核](verify_results.py)

**全 A 的 Rank IC 更高，为什么持有前 20 只却跑输自身基准？** 固定每 5 个交易日调仓，全 A 组合扣费后年化 8.90%，期末财富仅为自身池等权基准的 **0.986 倍**。同一股票池改为持有分数前 5% 时，期末财富比为 **1.517 倍**。持仓范围是值得进一步检验的变量。

![全 A 每五日调仓的三种持仓范围，前 20 只、前 5% 和前 10% 的相对财富分别为 0.986、1.517、1.425 倍](figures/research-question.png)

[固定持仓数](results/published_fixed_holdings_5d.csv)　·　[分数比例](results/published_top_percent_backtests.csv)　·　[净值曲线](figures/original_nav_curves.png)

## 分开看预测、股票池和执行

| 历史股票池 | Rank IC | G10 − G1 | 20 只扣费年化 | 最大回撤 | 期末财富比 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 沪深全 A 合格池 | 0.0869 | 20.56 bp/日 | 8.90% | −46.90% | 0.986 |
| 最小总市值 10% | 0.0651 | 12.38 bp/日 | 37.24% | −46.46% | 1.199 |

**预测。** [单因子统计](results/published_factor_metrics.csv) 使用 2021-01-04 至 2026-09-21 的共同成熟信号，标签取未来第 2–10 日的日收益均值。Rank IC 看整个截面的排序，对最前面 20 个位置没有单独保证。两池都按 5 年训练、1 年验证、下一年预测滚动，并集成三个种子。

**基准。** 订单信号期延至 2026-10-27。以扣费策略期末净值除以自身股票池零成本等权基准净值。小市值组合的净值为 5.848，同期自身池约 4.876。小市值池的高绝对收益不能全部归于模型。财富比代表全期相对结果，不能当作年化超额。

**执行。** 用 VeighNa（vn.py）做历史订单模拟。初始资金 100 万元，收盘固定名单与等权预算，次日按 VWAP 模拟成交，单边费用 5 bp。处理整手、T+1、涨跌停与公司行为。用事后日 VWAP 换算整手数量是一项近似，未模拟冲击、排队和容量。

每 5 日调仓时，全 A 前 5% 组合平均持有 211 只，前 10% 为 381.5 只。多个参数共享同一历史区间，观察到的差异还可能涉及分散程度、风格暴露与执行约束。当前汇总不足以区分这些来源，参数选择也没有独立留出期。

## 如何复核

```bash
python verify_results.py
```

脚本只用 Python 标准库。它从 [12 行已披露的回测参数](results/) 反推每组的基准净值范围，允许报告保留三位小数的舍入误差，并检查同一股票池的区间是否相交。

本仓库公开 2026-10-28 的研究报告、原图和汇总核验。未附订单引擎、逐笔账本和原始预测，无法仅凭汇总重放成交。关联的 [Qlib 滚动研究](https://github.com/crisen-7/qlib-alpha158-alpha360-research) 提供特征、训练与切分代码。

[相关研究 · 哪个模型值得进入组合检验](https://github.com/crisen-7/qlib-alpha158-alpha360-research)　·　[相关研究 · 小市值池的因子稳定性](https://github.com/crisen-7/a-share-cross-sectional-factors)
