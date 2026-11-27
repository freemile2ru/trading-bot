# Trend or range: which side a book may take (2026-11-27)

**Question.** The burst books should take longs only in an up-trend, shorts only in a down-trend, and both in a range.
The other systems' longs should open only in an up-trend. Which reading of the market decides "trend" and "range"?

**Answer.** No reading is proven. The burst books now use Wilder's ADX(14) on BTC's completed days (trend above 25,
until below 20, direction by +DI against −DI) because it was the least bad of five on their own history. The other
systems keep the rule they already had. Every entry the new gate refuses is scored, so the forward record can overturn it.

## What the published work supports

| Reading | Standard settings | Support | Main weakness |
|---|---|---|---|
| Price against a moving average; sign of past returns | 5–100-day averages; 1–4-week returns | Peer-reviewed, out of sample, on Bitcoin (Detzel et al. 2021; Liu & Tsyvinski; Dobrynskaya 2023: momentum to 2–4 weeks, reversal past a month) | Two states only; whipsaws in a range |
| ADX / DMI (Wilder) | 14 days; above 25 trend, below 20 none | Vendor convention | Lags; the lines cross often at low ADX |
| Kaufman efficiency ratio | 10–20 bars; below 0.3 sideways | Vendor convention | Thresholds do not transfer between instruments; no direction |
| Choppiness Index | 14 bars; above 61.8 chop, below 38.2 trend | Vendor convention | Same information as the efficiency ratio; no direction |
| Hurst exponent / variance ratio | ~500 observations | Methods disagree on the same Bitcoin data | Unreliable on short windows |
| Hidden-Markov states | 2–4 states | Some out-of-sample forecasting support | States sort by volatility, not direction |

No source compares these filters with each other, and none tests "ride bursts in trends, fade them in ranges" on crypto.

## What our own trades say (`backend/research/regime_side_lab.py`, hypotheses written first)

Five readings were scored: the system's current regime (20-day mean and the week), an SMA50 band, an
efficiency-ratio gate, a 7/14/28-day vote, and ADX.

**Burst books** (2026-07-27 → 11-23; first 60% of the days, then the rest). Mean per trade, kept | refused:

| Reading | First part | Second part |
|---|---|---|
| Current regime | +0.28% \| +1.16% | −0.57% \| +1.80% |
| SMA50 band | +0.94% \| −1.48% | +0.82% \| +1.71% |
| Efficiency ratio | +0.64% \| −0.44% | +1.06% \| +1.13% |
| 7/14/28-day vote | +0.79% \| −0.81% | +0.01% \| +2.11% |
| ADX(14) | +0.88% \| −2.01% | +1.18% \| +0.64% |

- In the second part every reading's refused trades made money. The long burst books earned most while BTC was
  falling (the calm-coin dip +1.83% a trade, the up-burst +2.14%), which is the opposite of the gate's premise.
- ADX is the only reading whose kept trades beat its refused ones in both parts. It also changes state least: 16 times
  a year against 82 for the current regime.
- The lab's tie-break named the current regime if nothing passed. It was not followed, because that reading would have
  refused the books' best trades. ADX was therefore chosen after the results were seen.

**Other systems' longs** (three years of 4h trades). Longs in the strongest names during an up-trend made +0.016R on
the unseen years and +0.045R on the last year under the current rule. No other reading beats it on both periods, so
`trading/long_regime.py` is unchanged.

**Shorts in a range.** Under the current rule, shorts opened in a range lost −0.059R / −0.025R against −0.018R / −0.009R
in a down-trend. A range therefore stays closed to the non-burst shorts.

## What was built

- `backend/trading/regime_side.py`: the ADX reading, the gate, and the record of refused entries (`/api/regime-side`).
- `backend/experiments/burst.py`: the four burst books ask the gate before each entry; it replaces the short gate there.
  `BURST_REGIME=off` turns it off.

## Sources

- Detzel, Liu, Strauss, Zhou, Zhu (2021), Financial Management: https://ideas.repec.org/a/bla/finmgt/v50y2021i1p107-137.html
- Liu & Tsyvinski, NBER w24877: https://www.nber.org/papers/w24877
- Dobrynskaya (2023): https://publications.hse.ru/en/view/811744977
- Rozario et al., arXiv 2009.12155: https://arxiv.org/abs/2009.12155
- Koki et al. (hidden-Markov models for crypto): https://arxiv.org/abs/2011.03741
- Shu, Yu & Mulvey (jump models, equities): https://arxiv.org/abs/2402.05272
- Shen, Urquhart & Wang (intraday momentum): https://centaur.reading.ac.uk/100181
- ADX: https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-directional-index-adx
- Efficiency ratio: https://www.luxalgo.com/library/concept/kaufman-efficiency-ratio.md
- Choppiness Index: https://www.tradingview.com/support/solutions/43000501980/
