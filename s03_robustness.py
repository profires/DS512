"""Customer-cluster resampling and split diagnostics for Scenario 03."""
import numpy as np
import pandas as pd

N = 10_000


def contributions(g, cutoff):
    """Additive customer totals preserve paired years and repeated orders."""
    years = g.order_date.dt.year
    shipped = g.sales_channel.ne("Store")
    slow = g.delivery_days.ge(cutoff)
    cols = {}
    for y in (2025, 2026):
        mask = years.eq(y) & g.order_date.dt.month.le(9)
        mk = mask & g.sales_channel.eq("Marketplace")
        for name, x in dict(n=mask, ret=mask & g.any_return, gross=g.order_value * mask,
                            loss=(g.order_value - g.order_net_revenue) * mask,
                            mk=mk, late=mk & slow).items():
            cols[f"{name}{y}"] = x
    for name, mask in (("fast", shipped & ~slow), ("slow", shipped & slow)):
        cols[name] = mask
        cols[name + "_ret"] = mask & g.any_return
    return pd.DataFrame(cols).groupby(g.customer_id).sum().astype(float)


def measures(t):
    def change(a, b):
        return t[a+"2026"]/t[b+"2026"] - t[a+"2025"]/t[b+"2025"]
    return pd.DataFrame(dict(return_change=change("ret", "n"), loss_change=change("loss", "gross"),
                             slow_change=change("late", "mk"),
                             return_gap=t.slow_ret/t.slow - t.fast_ret/t.fast)) * 100


def bootstrap(halves, cutoff, seed):
    rng = np.random.default_rng(seed)
    samples = {}
    for key, g in halves.items():
        c = contributions(g, cutoff)
        weights = rng.multinomial(len(c), np.full(len(c), 1/len(c)), size=N)
        # First row is the point estimate, followed by bootstrap draws.
        samples[key] = pd.DataFrame(np.vstack([c.sum(), weights @ c.to_numpy()]), columns=c.columns)
    samples["AB"] = samples["A"] + samples["B"]
    stats = {k: measures(v) for k, v in samples.items()}
    stats["A_minus_B"] = stats["A"] - stats["B"]
    return {k: {col: dict(estimate=float(x.iloc[0]), ci95=x.iloc[1:].quantile([.025, .975]).tolist())
                for col, x in values.items()} for k, values in stats.items()}


def composition(g, lines):
    def shares(x):
        return x.value_counts(normalize=True).round(5).to_dict()
    return dict(customers=g.customer_id.nunique(), orders=len(g), mean_order=g.order_value.mean(),
                frequency=g.groupby("customer_id").size().mean(), channel=shares(g.sales_channel),
                region=shares(g.region_at_order), year=shares(g.order_date.dt.year),
                customer_type=shares(g.drop_duplicates("customer_id").customer_type),
                category_by_line=shares(lines.category_at_sale))
