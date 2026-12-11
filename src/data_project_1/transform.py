import pandas as pd

def standardize_columns(r_data, w_data):
    r_data.columns = r_data.columns.str.replace(' ', '_')
    w_data.columns = w_data.columns.str.replace(' ', '_')
    return r_data, w_data

def add_wine_type(r_data, w_data):
    r_data['red_or_white'] = 'red'
    w_data['red_or_white'] = 'white'
    df_all = pd.concat([r_data, w_data], ignore_index=True)
    return df_all

def reject_invalid(df, text_columns=('red_or_white',)):
    """Remove bad rows and count them by reason.

    Each rejected row is counted under the first rule it breaks, in this order:
      missing_values   - any blank cell
      non_numeric      - a measurement column holds text like "abc"
      invalid_quality  - quality is not a whole number from 0 to 10
      negative_alcohol - alcohol is below 0

    Measurement columns are converted to numbers along the way, so the clean
    rows come back with numeric dtypes.
    Returns (clean_df, rejected) where rejected is {reason: count}.
    """
    numeric_cols = [c for c in df.columns if c not in text_columns]
    numbers = df[numeric_cols].apply(pd.to_numeric, errors='coerce')

    missing = df.isna().any(axis=1)
    non_numeric = numbers.isna().any(axis=1) & ~missing
    quality = numbers['quality']
    bad_quality = ~quality.between(0, 10) | (quality % 1 != 0)
    bad_alcohol = numbers['alcohol'] < 0

    rules = {
        'missing_values': missing,
        'non_numeric': non_numeric,
        'invalid_quality': bad_quality,
        'negative_alcohol': bad_alcohol,
    }
    rejected = {}
    already_rejected = pd.Series(False, index=df.index)
    for reason, broken in rules.items():
        new = broken & ~already_rejected
        rejected[reason] = int(new.sum())
        already_rejected |= new

    clean = df[~already_rejected].copy()
    clean[numeric_cols] = numbers[~already_rejected]
    clean['quality'] = clean['quality'].astype(int)
    return clean.reset_index(drop=True), rejected


def drop_duplicates(df_all):
    df_all_clean = df_all.drop_duplicates()
    return df_all_clean

def add_quality(df):
    df['quality_tier'] = pd.cut(
        df['quality'],
        bins=[-1, 5, 6, 10],
        labels=['low', 'medium', 'high'],
    )
    return df


def summarize(df):
    df_sum = (
        df.groupby(['red_or_white', 'quality'], as_index=False).agg(
            avg_alcohol=('alcohol', 'mean'),
            wine_count=('alcohol', 'size'),
        ).round({'avg_alcohol': 2})
        .sort_values(['red_or_white', 'quality'], ignore_index=True)
    )
    return df_sum