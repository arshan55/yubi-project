# AI audit note

Codex-generated quote sizing initially allowed a one-lot quote on the exposure-increasing side when remaining inventory capacity was zero. The issue came from applying a minimum-size clamp before the risk-capacity limit. Bid and ask capacities are now calculated independently, and a side is suppressed when its capacity is zero. The regression test `test_out_of_bound_inventory_suppresses_exposure_increasing_quote` covers the fix.
