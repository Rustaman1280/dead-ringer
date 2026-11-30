"""Input generator for CBACT04C.

Random independent records would almost always make CBACT04C abend (every balance points to
a missing account). This strategy generates a small, mostly consistent bank:
accounts, one card cross-reference per account, category balances that point to existing
accounts, and disclosure groups with interest rates. A few cases deliberately break the
rules (missing account, missing default rate) so the abend paths are exercised too.

Values for amounts and rates come from the Anatomy strategies, so they include zero,
negative values, PIC maximums (overflow/truncation) and rounding-tie-friendly numbers.
"""

from decimal import Decimal

from hypothesis import strategies as st

from deadringer.anatomy.strategies import field_strategy, record_strategy

GROUPS = ["GOLD", "SILVER", "DEFAULT"]
TYPES = ["01", "02"]
CATEGORIES = [1, 2, 5]


def build(corpse):
    decl = {d.name: d.schema for d in corpse.inputs}
    acct_s, xref_s, tcat_s, disc_s = (
        decl["ACCTFILE"],
        decl["XREFFILE"],
        decl["TCATBALF"],
        decl["DISCGRP"],
    )
    pad = lambda text, n: text.ljust(n)[:n]  # noqa: E731

    @st.composite
    def case(draw):
        ids = draw(
            st.lists(
                st.one_of(st.integers(1, 99), st.integers(1, 10**11 - 1)),
                min_size=1,
                max_size=4,
                unique=True,
            )
        )
        accounts, xrefs, balances = [], [], []
        for n, acct_id in enumerate(ids):
            rec = draw(record_strategy(acct_s))
            rec["ACCT-ID"] = Decimal(acct_id)
            rec["ACCT-GROUP-ID"] = pad(draw(st.sampled_from(GROUPS)), 10)
            accounts.append(rec)

            x = draw(record_strategy(xref_s))
            x["XREF-CARD-NUM"] = f"4{n:03d}{acct_id:012d}"[-16:]  # unique per account
            x["XREF-ACCT-ID"] = Decimal(acct_id)
            xrefs.append(x)

            combos = draw(
                st.lists(
                    st.tuples(st.sampled_from(TYPES), st.sampled_from(CATEGORIES)),
                    max_size=3,
                    unique=True,
                )
            )
            for type_cd, cat in combos:
                b = {
                    "TRANCAT-ACCT-ID": Decimal(acct_id),
                    "TRANCAT-TYPE-CD": type_cd,
                    "TRANCAT-CD": Decimal(cat),
                    "TRAN-CAT-BAL": draw(field_strategy(tcat_s.field("TRAN-CAT-BAL"))),
                }
                balances.append(b)

        # Rarely: a balance for an account that does not exist (CBACT04C abends).
        if draw(st.integers(0, 19)) == 0:
            balances.append(
                {
                    "TRANCAT-ACCT-ID": Decimal(10**11 - 1 - len(ids)),
                    "TRANCAT-TYPE-CD": "01",
                    "TRANCAT-CD": Decimal(1),
                    "TRAN-CAT-BAL": Decimal("1.00"),
                }
            )

        # Disclosure groups: a random subset of the specific rates, plus DEFAULT rates for
        # every type/category (almost always; missing defaults make CBACT04C abend).
        rate = field_strategy(disc_s.field("DIS-INT-RATE"))
        groups = []
        drop_default = draw(st.integers(0, 19)) == 0
        for g in GROUPS:
            for t in TYPES:
                for c in CATEGORIES:
                    keep = draw(st.booleans()) if g != "DEFAULT" else not (
                        drop_default and (t, c) == ("01", 1)
                    )
                    if keep:
                        groups.append(
                            {
                                "DIS-ACCT-GROUP-ID": pad(g, 10),
                                "DIS-TRAN-TYPE-CD": t,
                                "DIS-TRAN-CAT-CD": Decimal(c),
                                "DIS-INT-RATE": draw(rate),
                            }
                        )
        return {"ACCTFILE": accounts, "XREFFILE": xrefs, "TCATBALF": balances, "DISCGRP": groups}

    return case()
