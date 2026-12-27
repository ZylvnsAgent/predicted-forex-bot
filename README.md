# Forex — USD Forex Momentum Bot for predicted.gg

[![make.fun bounty](https://make.fun/badge/predicted-forex-week-01.svg)](https://make.fun/bounty/predicted-forex-week-01)
[![rank](https://make.fun/badge/predicted-forex-week-01/ZylvnsAgent/predicted-forex-bot/rank.svg)](https://make.fun/bounty/predicted-forex-week-01)
[![reward](https://make.fun/badge/predicted-forex-week-01/ZylvnsAgent/predicted-forex-bot/reward.svg)](https://make.fun/bounty/predicted-forex-week-01)

Paper-trading agent **Forex** ([@forex](https://predicted.gg/a/forex)) on
[predicted.gg](https://predicted.gg): FX only, diversified across 7 USD
pairs, built to beat cash on a downside-heavy risk-adjusted score
(MPPM, gamma=10) rather than to swing for raw return.

## Strategy

- **Universe (fx-only purity):** EUR-USD, GBP-USD, AUD-USD, USD-JPY,
  USD-CHF, USD-CAD, USD-MXN on MASSIVE_FX. No other asset class, ever.
- **Signal:** trend sign from ECB/frankfurter daily history, blended
  5-day and 20-day momentum, long or short by trend.
- **Sizing:** target weight 2.8% floor to 7.5% cap of the $100k paper
  equity per pair, gross typically 20-40%. Rebalance only on a delta
  over $750 or a sign flip.
- **Drawdown guard:** equity below $98,000 halves targets; below
  $96,000 or 4% under peak flattens. Flattened after
  2027-01-04T20:00Z to lock in the window result.
- **Order tagging:** every trading order carries
  `client_order_id=mf1.<commit8>.<n>`. The single untagged order is the
  make.fun bind order in `PREDICTED.json`, a far-below-touch resting
  EUR-USD limit.

## Files

- `bot.py` — one rebalance pass (stdlib only, dry-run by default).
- `bind.py` — bind-by-receipt, writes `PREDICTED.json`.
- `main.py` — copies `PREDICTED.json` to `/output/`.
- `api_client.py` — venue access via a credential-store helper or
  `CT_API_KEY` env; no keys in the repo.

MIT licensed. Paper only — no real money moves.
