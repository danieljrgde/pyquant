# Instruments

The things you can trade.

```{eval-rst}
.. currentmodule:: pyquant

.. autosummary::
   :toctree: api
   :nosignatures:

   Stock
   ETF
   SpotCrypto
   ForexPair
   Future
   Option
```

## Their options

```{eval-rst}
.. autosummary::
   :toctree: api
   :nosignatures:

   Currency
   OptionType
```

## Base classes

Every instrument is based on one of these. Subclass them for [your own](../learn/extending/instruments.md).

```{eval-rst}
.. autosummary::
   :toctree: api
   :nosignatures:

   Instrument
   Spot
   Derivative
```

To learn how to use them, read [](../learn/markets/futures.md) and [](../learn/extending/index.md).
