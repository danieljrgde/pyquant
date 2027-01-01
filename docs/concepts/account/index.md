# Your account

Every number in your portfolio follows from a few simple rules. These pages work through them with small examples you can check by hand.

1. **[](cash-and-equity.md)** What you own, when you buy, borrow or sell short.
2. **[](profit.md)** When a gain becomes real, and what belongs to a trade.
3. **[](buying-power.md)** What you can still spend.
4. **[](margin-calls.md)** What happens when it goes wrong.
5. **[](futures.md)** Why a future leaves your cash alone.
6. **[](expiry.md)** How a contract ends.

(account-settings)=
## All settings

A {py:class}`~pyquant.Broker` is an account. You decide how much money is in it, what trading costs, and what you're allowed to do:

| Setting | Default | Meaning |
|---|---|---|
| `cash` | Required | Your starting money |
| `commission` | 0.1% of the value | What the broker charges for each trade |
| `spread` | 0.05% | Distance between bid and ask, for data without quotes |
| `slippage` | 0.1% | How much worse you trade, for data without quotes |
| `volume_limit` | 0.1 | Your share of the volume of a bar or trade |
| `leverage` | 1 | How many times your equity you can invest. 1 means no borrowing |
| `short_selling` | `False` | Whether you can sell what you don't hold |
| `interest_rate` | 0.06 | Yearly interest on borrowed money |
| `borrow_fee` | 0.01 | Yearly fee on borrowed shares |
| `base_currency` | US dollars, or the first in `cash` | What results are in |
| `fill_model` | Chosen by your data | Replaces how orders fill |

All rates and shares are fractions: 0.01 is 1%.

```{toctree}
:hidden:

cash-and-equity
profit
buying-power
margin-calls
futures
expiry
```
