# search_logic.py
import re
import difflib
import pandas as pd
from sqlalchemy import create_engine, text
from mongo_logic import save_search


# --- 1) DB connection --------------------------------------------------------
# change password if needed
engine = create_engine(
    "mysql+pymysql://root:your_password@localhost:3306/housingDB",
    future=True,
)

# --- 2) Normalisation helpers -----------------------------------------------

def _basic_normalize(s: str) -> str:
    """lowercase + trim + collapse spaces"""
    return re.sub(r"\s+", " ", str(s).strip().lower())


def canonical_location(s: str) -> str:
    """
    Canonicalise a location / street string.

    Handles common abbreviations:
      bt / bkt -> bukit
      upp     -> upper
      tg      -> tanjong
      sth     -> south
      nth     -> north
      jln     -> jalan
      pk      -> park
    """
    s = _basic_normalize(s)
    repls = [
        ("bt ", "bukit "),
        ("bkt ", "bukit "),
        ("upp ", "upper "),
        ("tg ", "tanjong "),
        ("sth", "south"),
        ("nth", "north"),
        ("jln", "jalan"),
        ("pk", "park"),
    ]
    for old, new in repls:
        s = s.replace(old, new)
    return s


# --- 3) Load list of towns for fuzzy matching -------------------------------

with engine.begin() as conn:
    towns_df = pd.read_sql(
        text("SELECT DISTINCT LOWER(town) AS town FROM housing"),
        conn,
    )

TOWN_SET = set(towns_df["town"].tolist())


def parse_query(q: str):
    """
    Parse the raw user query and try to detect the town.

    Returns (town, full_canonical_query).
    If no reasonable town is found -> (None, full_canonical_query).
    """
    basic = _basic_normalize(q)
    if not basic:
        return None, ""

    tokens = basic.split()

    # 1) try exact match (single-word or multi-word towns)
    town = None
    # check longest prefixes first: "ang mo kio", "ang mo", "ang"
    for i in range(len(tokens), 0, -1):
        cand = " ".join(tokens[:i])
        if cand in TOWN_SET:
            town = cand
            break

    # 2) fuzzy match if still not found, based on first token
    if town is None:
        best = difflib.get_close_matches(tokens[0], list(TOWN_SET), n=1, cutoff=0.6)
        if best:
            town = best[0]
        else:
            # no reasonable town – we can still show nothing gracefully
            return None, canonical_location(basic)

    canon_full = canonical_location(basic)
    return town, canon_full


# --- 4) Plain SQL (only filter by town) -------------------------------------

SQL_HOUSING = """
SELECT 
   property_id AS flat_id,
   town,
   block,
   street_name,
   flat_type,
   storey_range,
   floor_area_sqm,
   remaining_lease,
   resale_price,
   street_name_clean
FROM housing
WHERE LOWER(town) = :town;
"""

SQL_SCHOOLS = """
SELECT
   school_id,
   town,
   school_name,
   level,
   clean_address,
   postal,
   nearest_mrt
FROM schools
WHERE LOWER(town) = :town;
"""


def _rank_by_street(df: pd.DataFrame, query_canon: str,
                    street_col: str, limit: int) -> pd.DataFrame:
    """
    Rank rows by similarity between street_col and query_canon.

    Adds:
      - similarity_score (0..1, higher = more similar)
      - match_type ('exact / very close', 'partial', 'weak')

    Results are sorted by similarity_score (descending), then by street_col.
    """
    if df.empty:
        return df

    df = df.copy()

    # If user only typed the town (no street part),
    # just show first N rows without scoring.
    if not query_canon:
        df["similarity_score"] = 0.0
        df["match_type"] = "no street in query"
        return df.head(limit)

    # Canonical form of each street / address in the dataframe
    canon_series = df[street_col].astype(str).map(canonical_location)

    # similarity score 0..1
    scores = canon_series.apply(
        lambda s: difflib.SequenceMatcher(None, s, query_canon).ratio()
    )

    df["similarity_score"] = scores

    # classify into match_type to make table easier to read
    def classify(score: float) -> str:
        if score >= 0.9:
            return "exact / very close"
        elif score >= 0.75:
            return "partial"
        else:
            return "weak"

    df["match_type"] = df["similarity_score"].apply(classify)

    # sort: higher score first, then street name
    df = df.sort_values(
        ["similarity_score", street_col],
        ascending=[False, True],
    )

    return df.head(limit)



# --- 6) Main search function -------------------------------------------------

def run_search(raw_query: str, limit: int = 400, user_id=None):
    """
    Main entry used by app.py.

    1. Detect / fuzzy-match town.
    2. Fetch all rows in that town (housing + schools).
    3. Derive street part from query (everything after town word).
    4. Fuzzy-rank streets/addresses so "Bedk south road" -> "Bedok South Road" on top.
    """
    town, canon_full = parse_query(raw_query)

    if town is None:
        # no town -> nothing to show, but no crash
        return pd.DataFrame(), pd.DataFrame()

    basic = _basic_normalize(raw_query)

    # street part = query without the town in front (if present)
    street_part = basic
    town_prefix = town + " "
    if basic.startswith(town_prefix):
        street_part = basic[len(town_prefix):]

    street_query_canon = canonical_location(street_part)

    params = {"town": town}

    with engine.begin() as conn:
        flats = pd.read_sql(text(SQL_HOUSING), conn, params=params)
        schools = pd.read_sql(text(SQL_SCHOOLS), conn, params=params)

    # fuzzy ranking within the town
    flats = _rank_by_street(flats, street_query_canon,
                            street_col="street_name_clean", limit=limit)
    schools = _rank_by_street(schools, street_query_canon,
                              street_col="clean_address", limit=limit)

    if user_id is not None:
        save_search(user_id, raw_query, len(flats), len(schools))

    return flats, schools
