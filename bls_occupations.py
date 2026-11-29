from real_bls_lookup import df


def get_all_occupations():

    return sorted(
        df["occ_title"]
        .unique()
        .tolist()
    )
