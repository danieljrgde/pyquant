# Fill models

The rules that decide when an order fills, how much of it, and at which price. The automatic one picks the right rules for your data, so you rarely need the others.

```{eval-rst}
.. currentmodule:: pyquant

.. autosummary::
   :toctree: ../api
   :nosignatures:

   ~pyquant.exchange.fill_models.AutomaticFillModel
   BarFillModel
   TradeFillModel
   OrderBookFillModel
   FillModel
```

`FillModel` is the base class for [your own](../../learn/extending/fill-rules.md). To learn how to use them, read [](../../concepts/fills/index.md).
